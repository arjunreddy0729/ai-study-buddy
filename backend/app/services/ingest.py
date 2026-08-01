"""Turn an uploaded PDF or text file into embedded, retrievable chunks.

This is what lets the app work on a 300-page textbook: instead of truncating
the material to fit a prompt, it is split, embedded once, and then only the
passages relevant to each request are sent to the model.
"""

import io
import logging

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Chunk, Document
from app.services.llm import get_embeddings

settings = get_settings()
logger = logging.getLogger(__name__)


class UnreadableDocument(Exception):
    """A problem with the file itself, safe to report back to the user."""


def extract_pages(data: bytes, filename: str) -> list[str]:
    """Return the text of each page. Plain text files come back as one page."""
    if filename.lower().endswith(".pdf"):
        try:
            reader = PdfReader(io.BytesIO(data))
            return [page.extract_text() or "" for page in reader.pages]
        except Exception as exc:
            raise UnreadableDocument(f"Could not read the PDF: {exc}") from exc

    try:
        return [data.decode("utf-8")]
    except UnicodeDecodeError as exc:
        raise UnreadableDocument("File is not valid UTF-8 text.") from exc


def split_pages(pages: list[str]) -> list[tuple[int, str]]:
    """Split page text into overlapping chunks, keeping the page number."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks: list[tuple[int, str]] = []
    for page_number, text in enumerate(pages, start=1):
        if not text or not text.strip():
            continue
        for piece in splitter.split_text(text):
            cleaned = piece.strip()
            if cleaned:
                chunks.append((page_number, cleaned))
    return chunks


def ingest_document(db: Session, document: Document, data: bytes, filename: str) -> Document:
    """Extract, split, embed, and store a document. Marks status on the row."""
    try:
        pages = extract_pages(data, filename)
        pieces = split_pages(pages)

        if not pieces:
            raise UnreadableDocument(
                "No selectable text found. Scanned PDFs need OCR before upload."
            )

        vectors = get_embeddings().embed_documents([text for _, text in pieces])

        db.add_all(
            [
                Chunk(
                    document_id=document.id,
                    position=index,
                    page=page,
                    content=text,
                    embedding=vector,
                )
                for index, ((page, text), vector) in enumerate(zip(pieces, vectors))
            ]
        )

        document.page_count = len(pages)
        document.chunk_count = len(pieces)
        document.status = "ready"
        document.error = ""
    except UnreadableDocument as exc:
        document.status = "failed"
        document.error = str(exc)[:300]
    except Exception:
        # Never surface provider errors to the client: they can carry key
        # fragments and internal detail. Log them, show something actionable.
        logger.exception("Indexing failed for document %s", document.id)
        document.status = "failed"
        document.error = "Could not index this document. Please try again shortly."

    db.commit()
    db.refresh(document)
    return document
