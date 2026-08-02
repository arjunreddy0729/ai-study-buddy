from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import TokenUsage

settings = get_settings()


def tokens_used_today(db: Session, user_id: int, today: date | None = None) -> int:
    today = today or date.today()
    row = db.execute(
        select(TokenUsage.tokens).where(
            TokenUsage.user_id == user_id, TokenUsage.day == today
        )
    ).scalar_one_or_none()
    return row or 0


def quota_snapshot(db: Session, user_id: int, today: date | None = None) -> dict:
    used = tokens_used_today(db, user_id, today)
    limit = settings.daily_token_quota
    return {"used": used, "limit": limit, "remaining": max(0, limit - used)}


def tokens_used_today_globally(db: Session, today: date | None = None) -> int:
    today = today or date.today()
    total = db.execute(
        select(func.coalesce(func.sum(TokenUsage.tokens), 0)).where(TokenUsage.day == today)
    ).scalar_one()
    return int(total or 0)


def enforce_quota(db: Session, user_id: int, today: date | None = None) -> None:
    """Reject the request if either the user's or the site's budget is spent.

    The global ceiling exists because the per-user quota alone cannot bound the
    bill: N users means N times the budget.
    """
    if tokens_used_today_globally(db, today) >= settings.global_daily_token_quota:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "This demo has reached its daily usage limit. Please try again tomorrow.",
        )

    if tokens_used_today(db, user_id, today) >= settings.daily_token_quota:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Daily token quota reached. It resets at midnight UTC.",
        )


def record_usage(db: Session, user_id: int, tokens: int, today: date | None = None) -> None:
    """Add to today's spend atomically, so parallel requests cannot lose counts."""
    if tokens <= 0:
        return

    today = today or date.today()
    statement = (
        insert(TokenUsage)
        .values(user_id=user_id, day=today, tokens=tokens)
        .on_conflict_do_update(
            constraint="uq_usage_user_day",
            set_={"tokens": TokenUsage.tokens + tokens},
        )
    )
    db.execute(statement)
    db.commit()
