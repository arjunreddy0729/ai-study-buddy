from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, get_owned_document
from app.models import Card, Document, User
from app.schemas import CardOut, DeckStatsOut, GenerateCardsRequest, RateCardRequest
from app.services.generate import generate_cards
from app.services.quota import enforce_quota, record_usage
from app.services.scheduling import next_due_date

router = APIRouter(prefix="/api/documents/{document_id}/cards", tags=["cards"])


@router.get("", response_model=list[CardOut])
def list_cards(document: Document = Depends(get_owned_document), db: Session = Depends(get_db)):
    return list(
        db.scalars(select(Card).where(Card.document_id == document.id).order_by(Card.id))
    )


@router.get("/due", response_model=list[CardOut])
def list_due(document: Document = Depends(get_owned_document), db: Session = Depends(get_db)):
    """Cards never reviewed, or scheduled for today or earlier."""
    return list(
        db.scalars(
            select(Card)
            .where(
                Card.document_id == document.id,
                or_(Card.due_date.is_(None), Card.due_date <= date.today()),
            )
            .order_by(Card.id)
        )
    )


@router.get("/stats", response_model=DeckStatsOut)
def stats(document: Document = Depends(get_owned_document), db: Session = Depends(get_db)):
    cards = list(db.scalars(select(Card).where(Card.document_id == document.id)))
    rated = [card for card in cards if card.rating]
    today = date.today()
    return DeckStatsOut(
        total=len(cards),
        reviewed=len(rated),
        due=sum(1 for c in cards if c.due_date is None or c.due_date <= today),
        hard=sum(1 for c in rated if c.rating == "hard"),
        medium=sum(1 for c in rated if c.rating == "medium"),
        easy=sum(1 for c in rated if c.rating == "easy"),
    )


@router.post("", response_model=list[CardOut], status_code=status.HTTP_201_CREATED)
def create_cards(
    payload: GenerateCardsRequest,
    document: Document = Depends(get_owned_document),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    enforce_quota(db, user.id)

    generated, tokens = generate_cards(db, document.id, payload.count, payload.focus)
    record_usage(db, user.id, tokens)

    if not generated:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "The model did not return usable flashcards"
        )

    db.execute(delete(Card).where(Card.document_id == document.id))
    cards = [
        Card(
            document_id=document.id,
            front=item["front"],
            back=item["back"],
            source_page=item["source_page"],
        )
        for item in generated
    ]
    db.add_all(cards)
    db.commit()

    return list(
        db.scalars(select(Card).where(Card.document_id == document.id).order_by(Card.id))
    )


@router.post("/{card_id}/rate", response_model=CardOut)
def rate(
    card_id: int,
    payload: RateCardRequest,
    document: Document = Depends(get_owned_document),
    db: Session = Depends(get_db),
):
    card = db.get(Card, card_id)
    if card is None or card.document_id != document.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Card not found")

    card.review_count += 1
    card.rating = payload.rating
    card.last_reviewed = date.today()
    card.due_date = next_due_date(payload.rating, card.review_count)
    db.commit()
    db.refresh(card)
    return card


@router.post("/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset(document: Document = Depends(get_owned_document), db: Session = Depends(get_db)):
    for card in db.scalars(select(Card).where(Card.document_id == document.id)):
        card.rating = None
        card.review_count = 0
        card.last_reviewed = None
        card.due_date = None
    db.commit()
