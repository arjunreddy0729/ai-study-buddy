"""Controls that stop strangers from spending the operator's API budget."""

from datetime import datetime, timedelta, timezone

import pytest

from app.config import get_settings
from app.models import SignupAttempt
from app.services.quota import record_usage
from app.services.signup_guard import purge_old_attempts

settings = get_settings()


def signup(client, email, invite_code=None):
    payload = {"email": email, "password": "correct-horse-1"}
    if invite_code is not None:
        payload["invite_code"] = invite_code
    return client.post("/api/auth/signup", json=payload)


@pytest.fixture
def invite_only(monkeypatch):
    monkeypatch.setattr(settings, "invite_code", "let-me-in-2026")


# ─── Invite code ──────────────────────────────────────────────────────────────

def test_signup_is_open_when_no_invite_code_is_configured(client):
    assert signup(client, "open@example.com").status_code == 201


def test_signup_is_refused_without_the_invite_code(client, invite_only):
    response = signup(client, "nope@example.com")
    assert response.status_code == 403
    assert "invite" in response.json()["detail"].lower()


def test_signup_is_refused_with_the_wrong_invite_code(client, invite_only):
    assert signup(client, "nope2@example.com", invite_code="guess").status_code == 403


def test_signup_succeeds_with_the_right_invite_code(client, invite_only):
    assert signup(client, "friend@example.com", invite_code="let-me-in-2026").status_code == 201


def test_the_invite_code_is_whitespace_tolerant(client, invite_only):
    assert signup(client, "sloppy@example.com", invite_code="  let-me-in-2026 ").status_code == 201


def test_login_still_works_for_existing_users_when_invites_are_on(client, invite_only):
    signup(client, "member@example.com", invite_code="let-me-in-2026")
    response = client.post(
        "/api/auth/login", json={"email": "member@example.com", "password": "correct-horse-1"}
    )
    assert response.status_code == 200


# ─── Per-IP rate limit ────────────────────────────────────────────────────────

def test_rapid_signups_from_one_address_are_throttled(client, monkeypatch):
    """The scripted-burner-account attack."""
    monkeypatch.setattr(settings, "signups_per_hour_per_ip", 3)

    codes = [signup(client, f"burner{i}@example.com").status_code for i in range(5)]

    assert codes[:3] == [201, 201, 201]
    assert codes[3:] == [429, 429]


def test_a_failed_signup_does_not_consume_the_rate_budget(client, monkeypatch):
    """A duplicate-email attempt shouldn't count against a legitimate user."""
    monkeypatch.setattr(settings, "signups_per_hour_per_ip", 2)

    assert signup(client, "first@example.com").status_code == 201
    assert signup(client, "first@example.com").status_code == 409
    assert signup(client, "second@example.com").status_code == 201


def test_old_attempts_stop_counting(client, db, monkeypatch):
    monkeypatch.setattr(settings, "signups_per_hour_per_ip", 2)

    signup(client, "a@example.com")
    signup(client, "b@example.com")
    assert signup(client, "c@example.com").status_code == 429

    stale = datetime.now(timezone.utc) - timedelta(hours=2)
    for attempt in db.query(SignupAttempt).all():
        attempt.created_at = stale
    db.commit()

    assert signup(client, "d@example.com").status_code == 201


def test_purging_removes_only_attempts_older_than_a_day(client, db):
    signup(client, "recent@example.com")
    attempt = db.query(SignupAttempt).one()
    assert purge_old_attempts(db) == 0

    attempt.created_at = datetime.now(timezone.utc) - timedelta(days=2)
    db.commit()
    assert purge_old_attempts(db) == 1


def test_the_forwarded_client_address_is_used_behind_a_proxy(client, monkeypatch):
    """On Render or Fly every request arrives from the proxy's own address."""
    monkeypatch.setattr(settings, "signups_per_hour_per_ip", 2)

    for i in range(2):
        assert (
            client.post(
                "/api/auth/signup",
                json={"email": f"one{i}@example.com", "password": "correct-horse-1"},
                headers={"X-Forwarded-For": "203.0.113.9, 10.0.0.1"},
            ).status_code
            == 201
        )

    blocked = client.post(
        "/api/auth/signup",
        json={"email": "one3@example.com", "password": "correct-horse-1"},
        headers={"X-Forwarded-For": "203.0.113.9, 10.0.0.1"},
    )
    assert blocked.status_code == 429

    # A different client address is unaffected.
    allowed = client.post(
        "/api/auth/signup",
        json={"email": "other@example.com", "password": "correct-horse-1"},
        headers={"X-Forwarded-For": "198.51.100.4, 10.0.0.1"},
    )
    assert allowed.status_code == 201


# ─── Global spend ceiling ─────────────────────────────────────────────────────

def test_the_site_wide_ceiling_stops_generation_for_everyone(
    client, document, stub_chat, auth_headers, monkeypatch, db
):
    """Per-user quotas cannot bound the bill; N users means N budgets."""
    body, headers = document
    stub_chat("An answer [1].")
    monkeypatch.setattr(settings, "global_daily_token_quota", 500)

    from app.models import User

    other = db.query(User).one()
    record_usage(db, other.id, 600)

    response = client.post(
        f"/api/documents/{body['id']}/chat",
        json={"question": "Anything?"},
        headers=headers,
    )
    assert response.status_code == 429
    assert "daily usage limit" in response.json()["detail"].lower()


def test_below_the_ceiling_requests_still_work(client, document, stub_chat, monkeypatch):
    body, headers = document
    stub_chat("An answer [1].")
    monkeypatch.setattr(settings, "global_daily_token_quota", 1_000_000)

    response = client.post(
        f"/api/documents/{body['id']}/chat",
        json={"question": "Anything?"},
        headers=headers,
    )
    assert response.status_code == 200
