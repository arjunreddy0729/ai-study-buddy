from fastapi import APIRouter, Depends, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, get_owned_document
from app.models import ChatMessage, Document, User
from app.schemas import AnswerOut, AskRequest, ChatMessageOut
from app.services.quota import enforce_quota, record_usage
from app.services.rag import answer_question

router = APIRouter(prefix="/api/documents/{document_id}/chat", tags=["chat"])


@router.get("", response_model=list[ChatMessageOut])
def history(document: Document = Depends(get_owned_document), db: Session = Depends(get_db)):
    return list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.document_id == document.id)
            .order_by(ChatMessage.id)
        )
    )


@router.post("", response_model=AnswerOut)
def ask(
    payload: AskRequest,
    document: Document = Depends(get_owned_document),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_quota(db, user.id)

    prior = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.document_id == document.id)
            .order_by(ChatMessage.id.desc())
            .limit(6)
        )
    )
    history_payload = [{"role": m.role, "content": m.content} for m in reversed(prior)]

    answer, citations, tokens = answer_question(
        db, document.id, payload.question, history_payload
    )

    db.add(ChatMessage(document_id=document.id, role="user", content=payload.question))
    db.add(
        ChatMessage(
            document_id=document.id,
            role="assistant",
            content=answer,
            citations=citations,
        )
    )
    db.commit()
    record_usage(db, user.id, tokens)

    return AnswerOut(answer=answer, citations=citations)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def clear(document: Document = Depends(get_owned_document), db: Session = Depends(get_db)):
    db.execute(delete(ChatMessage).where(ChatMessage.document_id == document.id))
    db.commit()
