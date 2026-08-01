"""Tests for the pure logic in utils.py — no Streamlit runtime required."""

import types

import pytest

import utils


# ─── truncate_content ─────────────────────────────────────────────────────────

def test_short_content_is_returned_untouched():
    assert utils.truncate_content("short notes", max_chars=100) == "short notes"


def test_content_at_the_limit_is_not_truncated():
    content = "x" * 50
    assert utils.truncate_content(content, max_chars=50) == content


def test_long_content_is_cut_and_marked():
    result = utils.truncate_content("x" * 200, max_chars=50)
    assert result.startswith("x" * 50)
    assert "truncated" in result
    assert result.count("x") == 50


# ─── call_openai_json ─────────────────────────────────────────────────────────

def _fake_client(content):
    """Minimal stand-in for the OpenAI client's response shape."""
    message = types.SimpleNamespace(content=content)
    choice = types.SimpleNamespace(message=message)
    response = types.SimpleNamespace(choices=[choice])
    completions = types.SimpleNamespace(create=lambda **kwargs: response)
    return types.SimpleNamespace(chat=types.SimpleNamespace(completions=completions))


@pytest.fixture
def stub_openai(monkeypatch):
    """Swap in a canned model response and silence Streamlit's error channel."""
    def _install(content):
        monkeypatch.setattr(utils, "get_openai_client", lambda: _fake_client(content))
        monkeypatch.setattr(utils.st, "error", lambda *a, **k: None)
    return _install


def test_plain_json_is_parsed(stub_openai):
    stub_openai('{"flashcards": [{"front": "Q", "back": "A"}]}')
    assert utils.call_openai_json("sys", "user") == {
        "flashcards": [{"front": "Q", "back": "A"}]
    }


def test_json_wrapped_in_markdown_fences_is_recovered(stub_openai):
    stub_openai('```json\n{"questions": [{"question": "Q1"}]}\n```')
    assert utils.call_openai_json("sys", "user") == {"questions": [{"question": "Q1"}]}


def test_unparseable_response_returns_none_instead_of_raising(stub_openai):
    stub_openai("I'm sorry, I can't produce that.")
    assert utils.call_openai_json("sys", "user") is None


def test_malformed_json_inside_fences_returns_none(stub_openai):
    stub_openai('```json\n{"questions": [oops\n```')
    assert utils.call_openai_json("sys", "user") is None


def test_api_failure_returns_none(monkeypatch):
    def boom():
        raise RuntimeError("rate limited")

    monkeypatch.setattr(utils, "get_openai_client", boom)
    monkeypatch.setattr(utils.st, "error", lambda *a, **k: None)
    assert utils.call_openai_json("sys", "user") is None
