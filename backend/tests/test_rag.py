import pytest

from app.services.ingest import extract_pages, split_pages
from app.services.rag import build_citations, parse_json_response, retrieve, sample_chunks


class FakeChunk:
    def __init__(self, chunk_id, page, content):
        self.id = chunk_id
        self.page = page
        self.content = content


def test_text_files_become_one_page():
    assert extract_pages(b"hello world", "notes.txt") == ["hello world"]


def test_non_utf8_upload_is_rejected():
    from app.services.ingest import UnreadableDocument

    with pytest.raises(UnreadableDocument):
        extract_pages(b"\xff\xfe\x00binary", "notes.txt")


def test_splitting_keeps_page_numbers():
    pieces = split_pages(["first page text", "second page text"])
    assert [page for page, _ in pieces] == [1, 2]


def test_blank_pages_are_skipped():
    pieces = split_pages(["real content here", "   ", ""])
    assert len(pieces) == 1
    assert pieces[0][0] == 1


def test_long_pages_split_into_several_chunks():
    long_page = ". ".join(f"Sentence number {i} about biology" for i in range(400))
    pieces = split_pages([long_page])
    assert len(pieces) > 1
    assert all(page == 1 for page, _ in pieces)


def test_retrieval_ranks_the_relevant_chunk_first(client, document, db, stub_embeddings):
    body, _ = document
    results = retrieve(db, body["id"], "chlorophyll pigment absorbs light", k=2)

    assert results
    assert "hlorophyll" in results[0].content


def test_retrieval_is_scoped_to_one_document(client, auth_headers, stub_embeddings, db):
    headers = auth_headers()
    first = client.post(
        "/api/documents",
        files={"file": ("a.txt", b"Alpha content about volcanoes and lava flows.", "text/plain")},
        headers=headers,
    ).json()
    second = client.post(
        "/api/documents",
        files={"file": ("b.txt", b"Beta content about medieval castles and moats.", "text/plain")},
        headers=headers,
    ).json()

    results = retrieve(db, first["id"], "castles", k=5)
    assert all(chunk.document_id == first["id"] for chunk in results)
    assert not any("castles" in chunk.content for chunk in results)
    assert second["id"] != first["id"]


def test_sampling_spreads_across_a_long_document(client, auth_headers, stub_embeddings, db):
    headers = auth_headers()
    text = "\n\n".join(
        f"Section {i} covers a distinct topic in considerable depth, with enough "
        f"supporting detail and worked explanation that it occupies real space on "
        f"the page rather than collapsing into its neighbours during splitting."
        for i in range(120)
    )
    body = client.post(
        "/api/documents",
        files={"file": ("long.txt", text.encode(), "text/plain")},
        headers=headers,
    ).json()

    assert body["chunk_count"] > 10
    sampled = sample_chunks(db, body["id"], limit=10)
    assert len(sampled) == 10
    positions = [chunk.position for chunk in sampled]
    assert positions == sorted(positions)
    assert positions[-1] > positions[0]


def test_citations_follow_the_numbers_the_model_used():
    chunks = [FakeChunk(10, 1, "first"), FakeChunk(11, 2, "second"), FakeChunk(12, 3, "third")]
    citations = build_citations(chunks, "As shown in [3] and also [1], the answer holds.")

    assert [c["number"] for c in citations] == [3, 1]
    assert [c["chunk_id"] for c in citations] == [12, 10]
    assert [c["page"] for c in citations] == [3, 1]


def test_citations_are_deduplicated():
    chunks = [FakeChunk(10, 1, "first"), FakeChunk(11, 2, "second")]
    citations = build_citations(chunks, "See [1], and again [1], and [1, 2].")
    assert [c["chunk_id"] for c in citations] == [10, 11]


def test_out_of_range_citation_numbers_are_ignored():
    chunks = [FakeChunk(10, 1, "first")]
    citations = build_citations(chunks, "According to [7] this is true, and [1] agrees.")
    assert [c["chunk_id"] for c in citations] == [10]


def test_an_uncited_answer_lists_no_sources():
    chunks = [FakeChunk(10, 1, "first"), FakeChunk(11, 2, "second")]
    assert build_citations(chunks, "No bracketed references at all.") == []


@pytest.mark.parametrize(
    "raw,expected",
    [
        ('{"a": 1}', {"a": 1}),
        ('```json\n{"a": 1}\n```', {"a": 1}),
        ('```\n{"a": 1}\n```', {"a": 1}),
        ('Sure! Here you go:\n{"a": 1}\nHope that helps.', {"a": 1}),
        ("[1, 2, 3]", [1, 2, 3]),
    ],
)
def test_json_parsing_tolerates_model_formatting(raw, expected):
    assert parse_json_response(raw) == expected


@pytest.mark.parametrize("raw", ["not json at all", "", "{broken", "```json\n{oops\n```"])
def test_unparseable_json_returns_none(raw):
    assert parse_json_response(raw) is None
