"""Checks on what the API is allowed to reveal."""

import pytest

from app.config import Settings


def test_provider_errors_are_not_leaked_to_the_client(client, auth_headers, monkeypatch):
    """A failing embedding call must not surface key fragments or stack detail."""
    from app.services import ingest

    class ExplodingEmbeddings:
        def embed_documents(self, texts):
            raise RuntimeError(
                "Error code: 401 - Incorrect API key provided: sk-secret-abc123"
            )

    monkeypatch.setattr(ingest, "get_embeddings", lambda: ExplodingEmbeddings())

    headers = auth_headers()
    response = client.post(
        "/api/documents",
        files={"file": ("notes.txt", b"Some genuine study material here.", "text/plain")},
        headers=headers,
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "failed"
    assert "sk-secret" not in body["error"]
    assert "401" not in body["error"]
    assert "try again" in body["error"].lower()


def test_file_problems_are_still_explained_to_the_user(client, auth_headers, stub_embeddings):
    """Errors the student can act on should stay specific."""
    headers = auth_headers()
    response = client.post(
        "/api/documents",
        files={"file": ("blank.txt", b"    \n\n   ", "text/plain")},
        headers=headers,
    )

    assert response.json()["error"]
    assert "OCR" in response.json()["error"]


def test_a_missing_document_and_someone_elses_are_indistinguishable(
    client, auth_headers, stub_embeddings
):
    """404 for both, so the API never confirms another user's document exists."""
    alice = auth_headers("alice@example.com")
    bob = auth_headers("bob@example.com")

    document_id = client.post(
        "/api/documents",
        files={"file": ("a.txt", b"Alice's material about geology.", "text/plain")},
        headers=alice,
    ).json()["id"]

    theirs = client.get(f"/api/documents/{document_id}", headers=bob)
    missing = client.get("/api/documents/999999", headers=bob)

    assert theirs.status_code == missing.status_code == 404
    assert theirs.json() == missing.json()


def test_production_config_rejects_the_default_jwt_secret():
    settings = Settings(
        environment="production",
        jwt_secret="change-me-in-production",
        openai_api_key="sk-real",
    )
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        settings.validate_for_production()


def test_production_config_rejects_a_short_jwt_secret():
    settings = Settings(environment="production", jwt_secret="tooshort", openai_api_key="sk-real")
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        settings.validate_for_production()


def test_production_config_requires_an_api_key():
    settings = Settings(environment="production", jwt_secret="x" * 40, openai_api_key="")
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        settings.validate_for_production()


def test_production_config_rejects_wildcard_cors():
    settings = Settings(
        environment="production",
        jwt_secret="x" * 40,
        openai_api_key="sk-real",
        cors_origins="*",
    )
    with pytest.raises(RuntimeError, match="CORS_ORIGINS"):
        settings.validate_for_production()


def test_a_sound_production_config_passes():
    settings = Settings(
        environment="production",
        jwt_secret="x" * 40,
        openai_api_key="sk-real",
        cors_origins="https://studybuddy.example.com",
    )
    settings.validate_for_production()


def test_development_config_is_not_policed():
    Settings(environment="development").validate_for_production()
