NOTES = b"Mitochondria produce ATP.\n\nRibosomes assemble proteins from amino acids.\n"


def upload(client, headers, name="notes.txt", data=NOTES, content_type="text/plain"):
    return client.post(
        "/api/documents",
        files={"file": (name, data, content_type)},
        headers=headers,
    )


def test_uploading_text_indexes_it(client, auth_headers, stub_embeddings):
    headers = auth_headers()
    response = upload(client, headers)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "ready"
    assert body["chunk_count"] >= 1
    assert body["title"] == "notes"


def test_uploaded_document_appears_in_the_library(client, auth_headers, stub_embeddings):
    headers = auth_headers()
    upload(client, headers)

    listing = client.get("/api/documents", headers=headers)
    assert listing.status_code == 200
    assert len(listing.json()) == 1


def test_upload_requires_authentication(client):
    assert upload(client, {}).status_code in (401, 403)


def test_unsupported_file_type_is_refused(client, auth_headers, stub_embeddings):
    headers = auth_headers()
    response = upload(client, headers, name="virus.exe", content_type="application/octet-stream")
    assert response.status_code == 415


def test_empty_file_is_refused(client, auth_headers, stub_embeddings):
    headers = auth_headers()
    assert upload(client, headers, data=b"").status_code == 400


def test_oversized_file_is_refused(client, auth_headers, stub_embeddings, monkeypatch):
    from app.routers import documents

    monkeypatch.setattr(documents.settings, "max_upload_mb", 0.0001)
    headers = auth_headers()
    response = upload(client, headers, data=b"x" * 5000)
    assert response.status_code == 413


def test_a_document_with_no_extractable_text_is_marked_failed(
    client, auth_headers, stub_embeddings
):
    headers = auth_headers()
    response = upload(client, headers, data=b"   \n\n   \n")

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "failed"
    assert "OCR" in body["error"] or "No selectable text" in body["error"]


def test_one_user_cannot_read_another_users_document(client, auth_headers, stub_embeddings):
    alice = auth_headers("alice@example.com")
    bob = auth_headers("bob@example.com")

    document_id = upload(client, alice).json()["id"]

    assert client.get(f"/api/documents/{document_id}", headers=alice).status_code == 200
    assert client.get(f"/api/documents/{document_id}", headers=bob).status_code == 404


def test_another_users_library_is_empty(client, auth_headers, stub_embeddings):
    alice = auth_headers("alice2@example.com")
    bob = auth_headers("bob2@example.com")
    upload(client, alice)

    assert client.get("/api/documents", headers=bob).json() == []


def test_one_user_cannot_delete_another_users_document(client, auth_headers, stub_embeddings):
    alice = auth_headers("alice3@example.com")
    bob = auth_headers("bob3@example.com")
    document_id = upload(client, alice).json()["id"]

    assert client.delete(f"/api/documents/{document_id}", headers=bob).status_code == 404
    assert client.get(f"/api/documents/{document_id}", headers=alice).status_code == 200


def test_deleting_a_document_removes_its_chunks(client, auth_headers, stub_embeddings, db):
    from app.models import Chunk

    headers = auth_headers()
    document_id = upload(client, headers).json()["id"]
    assert db.query(Chunk).filter(Chunk.document_id == document_id).count() > 0

    assert client.delete(f"/api/documents/{document_id}", headers=headers).status_code == 204
    assert db.query(Chunk).filter(Chunk.document_id == document_id).count() == 0
