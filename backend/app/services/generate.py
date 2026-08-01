"""Flashcard, quiz, summary, and study-plan generation grounded in retrieved text."""

from sqlalchemy.orm import Session

from app.services.rag import format_context, generate_json, sample_chunks

CARDS_SYSTEM = """You write flashcards for active recall from a student's own course \
material.

Use ONLY the numbered excerpts provided. Every card must be answerable from them.

Return JSON: {"cards": [{"front": "...", "back": "...", "source": 1}]}
- "front" is a question or term, one or two sentences at most
- "back" is a complete but concise answer
- "source" is the excerpt number the card came from
Cover distinct concepts; do not repeat the same idea twice."""

QUIZ_SYSTEM = """You write exam questions from a student's own course material.

Use ONLY the numbered excerpts provided. Every question and its correct answer must be \
verifiable from them.

Return JSON: {"questions": [{"question": "...", "options": ["A) ...", "B) ...", \
"C) ...", "D) ..."], "correct_answer": "A", "explanation": "...", "source": 1}]}
- "correct_answer" is the letter only
- "explanation" says why that option is right, referencing the material
- "source" is the excerpt number the question came from"""

SUMMARY_SYSTEM = """You summarise a student's course material for revision.

Use ONLY the numbered excerpts provided. Cite excerpts inline as [1], [2].
Use markdown: a short overview, then key concepts as bullets. Be faithful to the source \
and never add outside facts."""

PLAN_SYSTEM = """You are a study coach building a revision schedule grounded in spaced \
repetition and active recall.

Base the topics on the numbered excerpts provided — do not invent material the student \
does not have.

Return JSON:
{"overview": "...", "topics": ["..."], "days": [{"day": 1, "focus": "...",
 "tasks": [{"time": "30 min", "activity": "...", "type": "reading"}], "tip": "..."}],
 "final_tips": ["..."]}
Task types: reading, active_recall, testing, review, break.
Revisit earlier topics on later days so the schedule actually spaces repetition."""


def generate_cards(db: Session, document_id: int, count: int, focus: str) -> tuple[list[dict], int]:
    chunks = sample_chunks(db, document_id, limit=20)
    if not chunks:
        return [], 0

    focus_line = f"\n\nConcentrate on: {focus}" if focus else ""
    parsed, tokens = generate_json(
        CARDS_SYSTEM,
        f"Write exactly {count} flashcards.{focus_line}\n\nExcerpts:\n\n{format_context(chunks)}",
    )

    cards = (parsed or {}).get("cards", []) if isinstance(parsed, dict) else []
    result = []
    for card in cards:
        front = str(card.get("front", "")).strip()
        back = str(card.get("back", "")).strip()
        if not front or not back:
            continue
        result.append({"front": front, "back": back, "source_page": _page_of(chunks, card)})
    return result, tokens


def generate_quiz(
    db: Session, document_id: int, count: int, difficulty: str
) -> tuple[list[dict], int]:
    chunks = sample_chunks(db, document_id, limit=20)
    if not chunks:
        return [], 0

    parsed, tokens = generate_json(
        QUIZ_SYSTEM,
        f"Write exactly {count} multiple-choice questions at {difficulty} difficulty."
        f"\n\nExcerpts:\n\n{format_context(chunks)}",
    )

    questions = (parsed or {}).get("questions", []) if isinstance(parsed, dict) else []
    result = []
    for question in questions:
        options = [str(option) for option in question.get("options", []) if str(option).strip()]
        text = str(question.get("question", "")).strip()
        answer = str(question.get("correct_answer", "")).strip()
        if not text or len(options) < 2 or not answer:
            continue
        result.append(
            {
                "question": text,
                "options": options,
                "correct_answer": answer,
                "explanation": str(question.get("explanation", "")).strip(),
                "source_page": _page_of(chunks, question),
            }
        )
    return result, tokens


def generate_summary(db: Session, document_id: int, detail: str) -> tuple[str, list[dict], int]:
    from app.services.rag import build_citations

    chunks = sample_chunks(db, document_id, limit=24)
    if not chunks:
        return "", [], 0

    length = {
        "Brief": "about 150 words",
        "Balanced": "about 400 words",
        "Detailed": "about 800 words",
    }[detail]

    from langchain_core.messages import HumanMessage, SystemMessage

    from app.services.llm import get_chat_model, tokens_from_response

    response = get_chat_model(temperature=0.3).invoke(
        [
            SystemMessage(content=SUMMARY_SYSTEM),
            HumanMessage(
                content=f"Summarise in {length}.\n\nExcerpts:\n\n{format_context(chunks)}"
            ),
        ]
    )
    summary = str(response.content).strip()
    return summary, build_citations(chunks, summary), tokens_from_response(response)


def generate_plan(
    db: Session, document_id: int, days_until_exam: int, hours_per_day: int
) -> tuple[dict, int]:
    chunks = sample_chunks(db, document_id, limit=20)
    if not chunks:
        return {}, 0

    parsed, tokens = generate_json(
        PLAN_SYSTEM,
        f"Build a {days_until_exam}-day plan with {hours_per_day} hours available each day."
        f"\n\nExcerpts:\n\n{format_context(chunks)}",
    )
    return (parsed if isinstance(parsed, dict) else {}), tokens


def _page_of(chunks: list, item: dict) -> int:
    """Map a model-reported excerpt number back to its page."""
    try:
        index = int(item.get("source", 0))
    except (TypeError, ValueError):
        return 0
    if 1 <= index <= len(chunks):
        return chunks[index - 1].page
    return 0
