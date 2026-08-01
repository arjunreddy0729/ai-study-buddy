"""End-to-end tests over the study endpoints, with the model stubbed."""

import json
from datetime import date, timedelta

CARDS_REPLY = json.dumps(
    {
        "cards": [
            {"front": "What is chlorophyll?", "back": "The pigment that absorbs light.", "source": 1},
            {"front": "What does the Calvin cycle do?", "back": "Fixes CO2 into glucose.", "source": 2},
        ]
    }
)

QUIZ_REPLY = json.dumps(
    {
        "questions": [
            {
                "question": "Which pigment absorbs light?",
                "options": ["A) Chlorophyll", "B) Keratin", "C) Melanin", "D) Insulin"],
                "correct_answer": "A",
                "explanation": "Chlorophyll absorbs light in the thylakoid membrane.",
                "source": 1,
            }
        ]
    }
)

PLAN_REPLY = json.dumps(
    {
        "overview": "Three days of active recall",
        "topics": ["Photosynthesis"],
        "days": [
            {
                "day": 1,
                "focus": "Light reactions",
                "tasks": [{"time": "30 min", "activity": "Read", "type": "reading"}],
                "tip": "Draw the diagram",
            }
        ],
        "final_tips": ["Sleep well"],
    }
)


def test_asking_a_question_returns_a_grounded_answer(client, document, stub_chat):
    body, headers = document
    stub_chat("Chlorophyll absorbs light [1], which powers the Calvin cycle [2].")

    response = client.post(
        f"/api/documents/{body['id']}/chat",
        json={"question": "What absorbs light?"},
        headers=headers,
    )

    assert response.status_code == 200
    payload = response.json()
    assert "Chlorophyll" in payload["answer"]
    assert len(payload["citations"]) == 2
    assert all("page" in citation for citation in payload["citations"])


def test_chat_history_persists(client, document, stub_chat):
    body, headers = document
    stub_chat("An answer [1].")

    client.post(
        f"/api/documents/{body['id']}/chat",
        json={"question": "First question?"},
        headers=headers,
    )

    history = client.get(f"/api/documents/{body['id']}/chat", headers=headers).json()
    assert [m["role"] for m in history] == ["user", "assistant"]
    assert history[0]["content"] == "First question?"


def test_chat_can_be_cleared(client, document, stub_chat):
    body, headers = document
    stub_chat("An answer [1].")
    client.post(
        f"/api/documents/{body['id']}/chat", json={"question": "Q?"}, headers=headers
    )

    assert client.delete(f"/api/documents/{body['id']}/chat", headers=headers).status_code == 204
    assert client.get(f"/api/documents/{body['id']}/chat", headers=headers).json() == []


def test_another_user_cannot_read_the_chat(client, document, auth_headers, stub_chat):
    body, headers = document
    stub_chat("An answer [1].")
    client.post(
        f"/api/documents/{body['id']}/chat", json={"question": "Q?"}, headers=headers
    )

    intruder = auth_headers("intruder@example.com")
    assert client.get(f"/api/documents/{body['id']}/chat", headers=intruder).status_code == 404


def test_generating_flashcards_stores_them(client, document, stub_chat):
    body, headers = document
    stub_chat(CARDS_REPLY)

    response = client.post(
        f"/api/documents/{body['id']}/cards", json={"count": 4}, headers=headers
    )

    assert response.status_code == 201
    cards = response.json()
    assert len(cards) == 2
    assert cards[0]["front"] == "What is chlorophyll?"
    assert cards[0]["source_page"] == 1

    listed = client.get(f"/api/documents/{body['id']}/cards", headers=headers).json()
    assert len(listed) == 2


def test_regenerating_replaces_the_old_deck(client, document, stub_chat):
    body, headers = document
    stub_chat(CARDS_REPLY)
    client.post(f"/api/documents/{body['id']}/cards", json={"count": 4}, headers=headers)
    client.post(f"/api/documents/{body['id']}/cards", json={"count": 4}, headers=headers)

    assert len(client.get(f"/api/documents/{body['id']}/cards", headers=headers).json()) == 2


def test_unusable_model_output_is_reported_not_stored(client, document, stub_chat):
    body, headers = document
    stub_chat("I'm sorry, I can't help with that.")

    response = client.post(
        f"/api/documents/{body['id']}/cards", json={"count": 5}, headers=headers
    )
    assert response.status_code == 502
    assert client.get(f"/api/documents/{body['id']}/cards", headers=headers).json() == []


def test_rating_a_card_schedules_the_next_review(client, document, stub_chat):
    body, headers = document
    stub_chat(CARDS_REPLY)
    card_id = client.post(
        f"/api/documents/{body['id']}/cards", json={"count": 4}, headers=headers
    ).json()[0]["id"]

    response = client.post(
        f"/api/documents/{body['id']}/cards/{card_id}/rate",
        json={"rating": "easy"},
        headers=headers,
    )

    assert response.status_code == 200
    card = response.json()
    assert card["rating"] == "easy"
    assert card["review_count"] == 1
    assert card["due_date"] == (date.today() + timedelta(days=7)).isoformat()


def test_a_rated_card_drops_out_of_the_due_list(client, document, stub_chat):
    body, headers = document
    stub_chat(CARDS_REPLY)
    cards = client.post(
        f"/api/documents/{body['id']}/cards", json={"count": 4}, headers=headers
    ).json()

    assert len(client.get(f"/api/documents/{body['id']}/cards/due", headers=headers).json()) == 2

    client.post(
        f"/api/documents/{body['id']}/cards/{cards[0]['id']}/rate",
        json={"rating": "easy"},
        headers=headers,
    )

    due = client.get(f"/api/documents/{body['id']}/cards/due", headers=headers).json()
    assert len(due) == 1
    assert due[0]["id"] == cards[1]["id"]


def test_an_invalid_rating_is_refused(client, document, stub_chat):
    body, headers = document
    stub_chat(CARDS_REPLY)
    card_id = client.post(
        f"/api/documents/{body['id']}/cards", json={"count": 4}, headers=headers
    ).json()[0]["id"]

    response = client.post(
        f"/api/documents/{body['id']}/cards/{card_id}/rate",
        json={"rating": "impossible"},
        headers=headers,
    )
    assert response.status_code == 422


def test_deck_stats_reflect_ratings(client, document, stub_chat):
    body, headers = document
    stub_chat(CARDS_REPLY)
    cards = client.post(
        f"/api/documents/{body['id']}/cards", json={"count": 4}, headers=headers
    ).json()
    client.post(
        f"/api/documents/{body['id']}/cards/{cards[0]['id']}/rate",
        json={"rating": "hard"},
        headers=headers,
    )

    stats = client.get(f"/api/documents/{body['id']}/cards/stats", headers=headers).json()
    assert stats["total"] == 2
    assert stats["reviewed"] == 1
    assert stats["hard"] == 1


def test_quiz_generation_and_scoring(client, document, stub_chat):
    body, headers = document
    stub_chat(QUIZ_REPLY)

    quiz = client.post(
        f"/api/documents/{body['id']}/quiz", json={"count": 3}, headers=headers
    ).json()
    assert len(quiz["questions"]) == 1

    result = client.post(
        f"/api/documents/{body['id']}/quiz/submit",
        json={"questions": quiz["questions"], "answers": {"0": "A) Chlorophyll"}},
        headers=headers,
    ).json()

    assert result == {"score": 1, "total": 1, "percentage": 100}


def test_a_wrong_quiz_answer_scores_zero(client, document, stub_chat):
    body, headers = document
    stub_chat(QUIZ_REPLY)
    quiz = client.post(
        f"/api/documents/{body['id']}/quiz", json={"count": 3}, headers=headers
    ).json()

    result = client.post(
        f"/api/documents/{body['id']}/quiz/submit",
        json={"questions": quiz["questions"], "answers": {"0": "B) Keratin"}},
        headers=headers,
    ).json()

    assert result["score"] == 0
    assert result["percentage"] == 0


def test_quiz_attempts_are_recorded(client, document, stub_chat):
    body, headers = document
    stub_chat(QUIZ_REPLY)
    quiz = client.post(
        f"/api/documents/{body['id']}/quiz", json={"count": 3}, headers=headers
    ).json()
    client.post(
        f"/api/documents/{body['id']}/quiz/submit",
        json={"questions": quiz["questions"], "answers": {"0": "A) Chlorophyll"}},
        headers=headers,
    )

    attempts = client.get(
        f"/api/documents/{body['id']}/quiz/attempts", headers=headers
    ).json()
    assert len(attempts) == 1
    assert attempts[0]["score"] == 1


def test_summary_includes_citations(client, document, stub_chat):
    body, headers = document
    stub_chat("Photosynthesis converts light to chemical energy [1].")

    response = client.post(
        f"/api/documents/{body['id']}/summary", json={"detail": "Brief"}, headers=headers
    )

    assert response.status_code == 200
    assert response.json()["citations"]


def test_study_plan_is_generated_and_persisted(client, document, stub_chat):
    body, headers = document
    stub_chat(PLAN_REPLY)
    exam = (date.today() + timedelta(days=3)).isoformat()

    created = client.post(
        f"/api/documents/{body['id']}/plan",
        json={"exam_date": exam, "hours_per_day": 2},
        headers=headers,
    )
    assert created.status_code == 200
    assert created.json()["plan"]["overview"] == "Three days of active recall"

    fetched = client.get(f"/api/documents/{body['id']}/plan", headers=headers).json()
    assert fetched["plan"]["overview"] == "Three days of active recall"
    assert fetched["exam_date"] == exam


def test_a_plan_needs_a_future_exam_date(client, document, stub_chat):
    body, headers = document
    stub_chat(PLAN_REPLY)

    response = client.post(
        f"/api/documents/{body['id']}/plan",
        json={"exam_date": date.today().isoformat(), "hours_per_day": 2},
        headers=headers,
    )
    assert response.status_code == 400
