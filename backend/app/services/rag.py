"""Retrieval over a user's own documents, and the grounded answers built on it."""

import json
import re

from langchain_core.messages import HumanMessage, SystemMessage
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Chunk
from app.services.llm import get_chat_model, get_embeddings, tokens_from_response

settings = get_settings()

# [3], and the grouped form models sometimes write instead: [1, 4]
CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")

ANSWER_SYSTEM_PROMPT = """You are a patient tutor helping a student understand their own \
course material.

Answer using ONLY the numbered excerpts provided. If the excerpts do not contain the \
answer, say so plainly and suggest what the student should look for instead — never \
invent facts or draw on outside knowledge.

Cite the excerpts you used inline as [1], [2], and so on. Explain clearly, use examples, \
and format with markdown."""


def retrieve(db: Session, document_id: int, query: str, k: int | None = None) -> list[Chunk]:
    """The k passages of this document closest to the query, nearest first."""
    k = k or settings.retrieval_k
    query_vector = get_embeddings().embed_query(query)

    return list(
        db.scalars(
            select(Chunk)
            .where(Chunk.document_id == document_id)
            .order_by(Chunk.embedding.cosine_distance(query_vector))
            .limit(k)
        )
    )


def sample_chunks(db: Session, document_id: int, limit: int = 24) -> list[Chunk]:
    """An even spread of passages across the whole document.

    Used for whole-document tasks (summaries, plans) where a single query would
    bias retrieval toward one section.
    """
    all_chunks = list(
        db.scalars(
            select(Chunk).where(Chunk.document_id == document_id).order_by(Chunk.position)
        )
    )
    if len(all_chunks) <= limit:
        return all_chunks

    step = len(all_chunks) / limit
    return [all_chunks[int(i * step)] for i in range(limit)]


def format_context(chunks: list[Chunk]) -> str:
    return "\n\n".join(
        f"[{index}] (page {chunk.page})\n{chunk.content}"
        for index, chunk in enumerate(chunks, start=1)
    )


def build_citations(chunks: list[Chunk], answer: str) -> list[dict]:
    """Return the excerpts the answer cites, in the order it cites them.

    Each keeps the number it has in the text, so [3] in the answer is source 3
    in the list. An answer that cites nothing gets no sources: listing passages
    it never pointed to would make it look better supported than it is.
    """
    seen: list[int] = []
    for group in CITATION.findall(answer):
        for number in map(int, group.split(",")):
            if 1 <= number <= len(chunks) and number not in seen:
                seen.append(number)

    return [
        {
            "number": number,
            "chunk_id": chunks[number - 1].id,
            "page": chunks[number - 1].page,
            "excerpt": chunks[number - 1].content[:400],
        }
        for number in seen
    ]


def answer_question(
    db: Session, document_id: int, question: str, history: list[dict] | None = None
) -> tuple[str, list[dict], int]:
    """Answer a question from the document. Returns (answer, citations, tokens)."""
    chunks = retrieve(db, document_id, question)
    if not chunks:
        return ("This document has no indexed content yet.", [], 0)

    messages = [SystemMessage(content=ANSWER_SYSTEM_PROMPT)]
    for turn in (history or [])[-6:]:
        role = turn.get("role")
        content = turn.get("content", "")
        if role == "user":
            messages.append(HumanMessage(content=content))
        elif role == "assistant":
            messages.append(SystemMessage(content=f"Your previous answer: {content}"))

    messages.append(
        HumanMessage(
            content=f"Excerpts from the student's material:\n\n{format_context(chunks)}"
            f"\n\nQuestion: {question}"
        )
    )

    response = get_chat_model().invoke(messages)
    answer = str(response.content).strip()
    return answer, build_citations(chunks, answer), tokens_from_response(response)


def parse_json_response(raw: str) -> dict | list | None:
    """Parse model JSON, tolerating markdown fences around it."""
    text = raw.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    match = re.search(r"[{\[].*[}\]]", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass

    return None


def generate_json(system_prompt: str, user_prompt: str) -> tuple[dict | list | None, int]:
    """Ask the model for JSON and parse it. Returns (parsed, tokens)."""
    response = get_chat_model(temperature=0.4).invoke(
        [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
    )
    return parse_json_response(str(response.content)), tokens_from_response(response)
