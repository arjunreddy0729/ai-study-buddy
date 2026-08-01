import pytest

from app.security import create_access_token, hash_password, verify_password


def test_signup_returns_a_usable_token(client):
    response = client.post(
        "/api/auth/signup", json={"email": "new@example.com", "password": "correct-horse-1"}
    )
    assert response.status_code == 201
    token = response.json()["access_token"]

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "new@example.com"


def test_signup_rejects_a_duplicate_email(client):
    payload = {"email": "dup@example.com", "password": "correct-horse-1"}
    assert client.post("/api/auth/signup", json=payload).status_code == 201
    assert client.post("/api/auth/signup", json=payload).status_code == 409


def test_signup_rejects_a_short_password(client):
    response = client.post("/api/auth/signup", json={"email": "a@example.com", "password": "short"})
    assert response.status_code == 422


def test_signup_rejects_a_malformed_email(client):
    response = client.post(
        "/api/auth/signup", json={"email": "not-an-email", "password": "correct-horse-1"}
    )
    assert response.status_code == 422


def test_login_succeeds_with_the_right_password(client):
    client.post(
        "/api/auth/signup", json={"email": "login@example.com", "password": "correct-horse-1"}
    )
    response = client.post(
        "/api/auth/login", json={"email": "login@example.com", "password": "correct-horse-1"}
    )
    assert response.status_code == 200
    assert response.json()["access_token"]


def test_login_fails_with_the_wrong_password(client):
    client.post(
        "/api/auth/signup", json={"email": "login2@example.com", "password": "correct-horse-1"}
    )
    response = client.post(
        "/api/auth/login", json={"email": "login2@example.com", "password": "wrong-password"}
    )
    assert response.status_code == 401


def test_login_is_case_insensitive_on_email(client):
    client.post(
        "/api/auth/signup", json={"email": "Case@Example.com", "password": "correct-horse-1"}
    )
    response = client.post(
        "/api/auth/login", json={"email": "case@example.com", "password": "correct-horse-1"}
    )
    assert response.status_code == 200


def test_unknown_email_and_wrong_password_look_identical(client):
    """The error must not reveal whether an account exists."""
    client.post(
        "/api/auth/signup", json={"email": "known@example.com", "password": "correct-horse-1"}
    )
    wrong = client.post(
        "/api/auth/login", json={"email": "known@example.com", "password": "nope-nope-nope"}
    )
    missing = client.post(
        "/api/auth/login", json={"email": "ghost@example.com", "password": "nope-nope-nope"}
    )
    assert wrong.status_code == missing.status_code == 401
    assert wrong.json()["detail"] == missing.json()["detail"]


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer not-a-real-token"},
        {"Authorization": "Bearer "},
    ],
)
def test_protected_routes_reject_bad_credentials(client, headers):
    assert client.get("/api/auth/me", headers=headers).status_code in (401, 403)


def test_token_for_a_deleted_user_is_refused(client, db):
    from app.models import User

    headers_token = client.post(
        "/api/auth/signup", json={"email": "gone@example.com", "password": "correct-horse-1"}
    ).json()["access_token"]

    user = db.query(User).filter(User.email == "gone@example.com").one()
    db.delete(user)
    db.commit()

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {headers_token}"})
    assert response.status_code == 401


def test_passwords_are_hashed_not_stored(client, db):
    from app.models import User

    client.post(
        "/api/auth/signup", json={"email": "hash@example.com", "password": "correct-horse-1"}
    )
    user = db.query(User).filter(User.email == "hash@example.com").one()

    assert user.password_hash != "correct-horse-1"
    assert user.password_hash.startswith("$2")
    assert verify_password("correct-horse-1", user.password_hash)


def test_verify_password_rejects_a_corrupt_hash():
    assert verify_password("anything", "not-a-bcrypt-hash") is False


def test_hashes_are_salted():
    assert hash_password("same-password") != hash_password("same-password")


def test_expired_token_is_rejected(client, monkeypatch):
    from app.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "access_token_ttl_minutes", -1)

    client.post(
        "/api/auth/signup", json={"email": "expired@example.com", "password": "correct-horse-1"}
    )
    stale = create_access_token(1)

    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {stale}"})
    assert response.status_code == 401
