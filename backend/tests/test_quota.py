from datetime import date, timedelta

import pytest

from app.services.quota import quota_snapshot, record_usage, tokens_used_today
from app.services.scheduling import next_due_date, next_interval


def _user_id(client, email="quota@example.com"):
    from app.models import User
    from app.db import SessionLocal

    client.post("/api/auth/signup", json={"email": email, "password": "correct-horse-1"})
    with SessionLocal() as session:
        return session.query(User).filter(User.email == email).one().id


def test_usage_starts_at_zero(client, db):
    user_id = _user_id(client)
    assert tokens_used_today(db, user_id) == 0


def test_usage_accumulates_across_calls(client, db):
    user_id = _user_id(client)
    record_usage(db, user_id, 100)
    record_usage(db, user_id, 250)
    assert tokens_used_today(db, user_id) == 350


def test_usage_is_tracked_per_day(client, db):
    user_id = _user_id(client)
    yesterday = date.today() - timedelta(days=1)
    record_usage(db, user_id, 500, today=yesterday)
    record_usage(db, user_id, 30)

    assert tokens_used_today(db, user_id, today=yesterday) == 500
    assert tokens_used_today(db, user_id) == 30


def test_usage_is_tracked_per_user(client, db):
    first = _user_id(client, "one@example.com")
    second = _user_id(client, "two@example.com")
    record_usage(db, first, 400)

    assert tokens_used_today(db, first) == 400
    assert tokens_used_today(db, second) == 0


def test_zero_and_negative_usage_is_ignored(client, db):
    user_id = _user_id(client)
    record_usage(db, user_id, 0)
    record_usage(db, user_id, -50)
    assert tokens_used_today(db, user_id) == 0


def test_quota_snapshot_reports_remaining(client, db):
    from app.config import get_settings

    user_id = _user_id(client)
    record_usage(db, user_id, 1000)
    snapshot = quota_snapshot(db, user_id)

    assert snapshot["used"] == 1000
    assert snapshot["limit"] == get_settings().daily_token_quota
    assert snapshot["remaining"] == snapshot["limit"] - 1000


def test_exhausted_quota_blocks_generation(client, document, stub_chat, monkeypatch, db):
    """A user who has spent their budget gets 429, not a surprise bill."""
    from app.services import quota

    body, headers = document
    monkeypatch.setattr(quota.settings, "daily_token_quota", 10)
    stub_chat("An answer [1].")

    first = client.post(
        f"/api/documents/{body['id']}/chat", json={"question": "Q?"}, headers=headers
    )
    assert first.status_code == 200

    second = client.post(
        f"/api/documents/{body['id']}/chat", json={"question": "Again?"}, headers=headers
    )
    assert second.status_code == 429


def test_quota_endpoint_reflects_spend(client, document, stub_chat):
    body, headers = document
    stub_chat("An answer [1].", tokens=321)
    client.post(f"/api/documents/{body['id']}/chat", json={"question": "Q?"}, headers=headers)

    snapshot = client.get("/api/auth/quota", headers=headers).json()
    assert snapshot["used"] == 321
    assert snapshot["remaining"] == snapshot["limit"] - 321


@pytest.mark.parametrize(
    "rating,review_count,expected",
    [
        ("hard", 1, 1),
        ("hard", 9, 1),
        ("medium", 1, 3),
        ("medium", 3, 9),
        ("easy", 1, 7),
        ("easy", 4, 28),
    ],
)
def test_next_interval(rating, review_count, expected):
    assert next_interval(rating, review_count) == expected


def test_unknown_rating_is_rejected():
    with pytest.raises(ValueError):
        next_interval("terrible", 1)


def test_due_date_is_today_plus_the_interval():
    today = date(2026, 8, 1)
    assert next_due_date("easy", 2, today=today) == today + timedelta(days=14)
