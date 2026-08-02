"""Controls on account creation.

Inference is billed to the operator's API key, so an open signup form is a
direct route to someone else's bill. Two independent controls:

- an optional invite code, which makes the demo effectively private
- a per-IP hourly rate limit, which blunts scripted signups even when open
"""

import hmac
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import SignupAttempt

settings = get_settings()


def client_ip(request: Request) -> str:
    """Best-effort client address, honouring one proxy hop.

    Platforms like Render and Fly terminate TLS and forward the real address in
    X-Forwarded-For. The left-most entry is the client; the rest are proxies.
    """
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


def check_invite_code(supplied: str | None) -> None:
    """Require the invite code when one is configured."""
    expected = settings.invite_code
    if not expected:
        return

    if not supplied or not hmac.compare_digest(supplied.strip(), expected):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "This demo is invite-only. Ask the author for an invite code.",
        )


def check_signup_rate(db: Session, ip: str, now: datetime | None = None) -> None:
    """Reject if this address has created too many accounts in the last hour."""
    now = now or datetime.now(timezone.utc)
    since = now - timedelta(hours=1)

    recent = db.execute(
        select(func.count(SignupAttempt.id)).where(
            SignupAttempt.ip_address == ip, SignupAttempt.created_at >= since
        )
    ).scalar_one()

    if recent >= settings.signups_per_hour_per_ip:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many accounts created from this address. Try again later.",
        )


def record_signup_attempt(db: Session, ip: str) -> None:
    db.add(SignupAttempt(ip_address=ip))
    db.commit()


def purge_old_attempts(db: Session, now: datetime | None = None) -> int:
    """Drop attempts older than a day so the table cannot grow without bound."""
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=1)
    deleted = (
        db.query(SignupAttempt).filter(SignupAttempt.created_at < cutoff).delete()
    )
    db.commit()
    return deleted
