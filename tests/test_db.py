from datetime import date, timedelta

import pytest

CARDS = [
    {"front": "What is a neuron?", "back": "The basic unit of a neural network."},
    {"front": "Define backpropagation", "back": "Gradient computation via the chain rule."},
    {"front": "What is an epoch?", "back": "One full pass over the training set."},
]


# ─── Materials ────────────────────────────────────────────────────────────────

def test_same_content_returns_same_material_id(db):
    first = db.upsert_material("Lecture 1: Neural Networks\nSome notes.")
    second = db.upsert_material("Lecture 1: Neural Networks\nSome notes.")
    assert first == second
    assert len(db.list_materials()) == 1


def test_different_content_creates_separate_materials(db):
    a = db.upsert_material("Lecture 1")
    b = db.upsert_material("Lecture 2")
    assert a != b
    assert len(db.list_materials()) == 2


def test_title_defaults_to_first_nonblank_line(db):
    db.upsert_material("\n\n  Photosynthesis Basics  \nrest of the notes")
    assert db.list_materials()[0]["title"] == "Photosynthesis Basics"


def test_empty_content_rejected(db):
    with pytest.raises(ValueError):
        db.upsert_material("   ")


# ─── Visitor isolation ────────────────────────────────────────────────────────

ALICE = "alice-token"
BOB = "bob-token"


def test_visitors_only_see_their_own_materials(db):
    db.upsert_material("Alice's biology notes", ALICE)
    db.upsert_material("Bob's chemistry notes", BOB)

    assert [m["title"] for m in db.list_materials(ALICE)] == ["Alice's biology notes"]
    assert [m["title"] for m in db.list_materials(BOB)] == ["Bob's chemistry notes"]


def test_identical_uploads_stay_separate_per_visitor(db):
    """Two students uploading the same textbook must not share a deck."""
    shared_pdf = "Chapter 3: Thermodynamics"
    alice_id = db.upsert_material(shared_pdf, ALICE)
    bob_id = db.upsert_material(shared_pdf, BOB)

    assert alice_id != bob_id

    db.save_deck(alice_id, CARDS)
    assert db.latest_deck(alice_id) is not None
    assert db.latest_deck(bob_id) is None


def test_get_material_refuses_another_visitors_id(db):
    alice_id = db.upsert_material("Alice's private notes", ALICE)

    assert db.get_material(alice_id, ALICE)["title"] == "Alice's private notes"
    assert db.get_material(alice_id, BOB) is None


def test_legacy_database_without_owner_key_is_migrated(db, tmp_path):
    """A database written before scoping existed must still open and read."""
    import sqlite3

    legacy_path = tmp_path / "legacy.db"
    legacy = sqlite3.connect(legacy_path)
    legacy.executescript(
        """
        CREATE TABLE materials (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            content_hash  TEXT NOT NULL UNIQUE,
            title         TEXT NOT NULL,
            content       TEXT NOT NULL,
            created_at    TEXT NOT NULL
        );
        INSERT INTO materials (content_hash, title, content, created_at)
        VALUES ('abc123', 'Old notes', 'legacy content', '2026-07-01T09:00:00');
        """
    )
    legacy.commit()
    legacy.close()

    db.reset_connection()
    db.DB_PATH = str(legacy_path)

    # Pre-scoping rows land in the unowned bucket and remain readable.
    migrated = db.list_materials("")
    assert [m["title"] for m in migrated] == ["Old notes"]

    # And the rebuilt table accepts owner-scoped writes.
    assert db.upsert_material("legacy content", ALICE) != migrated[0]["id"]


# ─── Decks and cards ──────────────────────────────────────────────────────────

def test_deck_round_trips_cards_in_order(db):
    material_id = db.upsert_material("notes")
    deck_id = db.save_deck(material_id, CARDS, "Question → Answer")

    cards = db.get_cards(deck_id)
    assert [c["front"] for c in cards] == [c["front"] for c in CARDS]
    assert all(c["rating"] is None for c in cards)


def test_latest_deck_returns_most_recent(db):
    material_id = db.upsert_material("notes")
    db.save_deck(material_id, CARDS)
    newest = db.save_deck(material_id, CARDS[:1])
    assert db.latest_deck(material_id) == newest


def test_latest_deck_is_none_when_nothing_saved(db):
    assert db.latest_deck(db.upsert_material("notes")) is None


# ─── Spaced repetition ────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "rating,review_count,expected",
    [
        ("hard", 1, 1),
        ("hard", 5, 1),      # hard always drags the card back to tomorrow
        ("medium", 1, 3),
        ("medium", 3, 9),    # interval widens with each review
        ("easy", 1, 7),
        ("easy", 4, 28),
    ],
)
def test_next_interval(db, rating, review_count, expected):
    assert db.next_interval(rating, review_count) == expected


def test_rating_a_card_schedules_next_review(db):
    material_id = db.upsert_material("notes")
    deck_id = db.save_deck(material_id, CARDS)
    card = db.get_cards(deck_id)[0]

    today = date(2026, 8, 1)
    result = db.rate_card(card["id"], "easy", today=today)

    assert result["review_count"] == 1
    assert result["due_date"] == (today + timedelta(days=7)).isoformat()

    stored = db.get_cards(deck_id)[0]
    assert stored["rating"] == "easy"
    assert stored["last_reviewed"] == today.isoformat()


def test_repeated_easy_ratings_push_the_due_date_further_out(db):
    material_id = db.upsert_material("notes")
    deck_id = db.save_deck(material_id, CARDS)
    card_id = db.get_cards(deck_id)[0]["id"]

    today = date(2026, 8, 1)
    first = db.rate_card(card_id, "easy", today=today)
    second = db.rate_card(card_id, "easy", today=today)

    assert second["due_date"] > first["due_date"]


def test_rating_survives_a_reconnect(db):
    """The refresh-loses-everything bug this layer exists to fix."""
    material_id = db.upsert_material("notes")
    deck_id = db.save_deck(material_id, CARDS)
    db.rate_card(db.get_cards(deck_id)[0]["id"], "hard")

    db.reset_connection()  # simulates the browser refresh / process restart

    assert db.get_cards(deck_id)[0]["rating"] == "hard"


def test_unknown_rating_rejected(db):
    material_id = db.upsert_material("notes")
    deck_id = db.save_deck(material_id, CARDS)
    with pytest.raises(ValueError):
        db.rate_card(db.get_cards(deck_id)[0]["id"], "impossible")


def test_rating_a_missing_card_raises(db):
    with pytest.raises(KeyError):
        db.rate_card(9999, "easy")


def test_deck_stats_counts_by_rating(db):
    material_id = db.upsert_material("notes")
    deck_id = db.save_deck(material_id, CARDS)
    cards = db.get_cards(deck_id)
    db.rate_card(cards[0]["id"], "hard")
    db.rate_card(cards[1]["id"], "easy")

    stats = db.deck_stats(deck_id)
    assert stats == {"total": 3, "reviewed": 2, "hard": 1, "medium": 0, "easy": 1}


def test_due_cards_excludes_cards_scheduled_for_later(db):
    material_id = db.upsert_material("notes")
    deck_id = db.save_deck(material_id, CARDS)
    cards = db.get_cards(deck_id)

    today = date(2026, 8, 1)
    db.rate_card(cards[0]["id"], "easy", today=today)    # due in 7 days
    db.rate_card(cards[1]["id"], "hard", today=today)    # due tomorrow

    due_now = {c["id"] for c in db.due_cards(deck_id, today=today)}
    assert cards[0]["id"] not in due_now
    assert cards[1]["id"] not in due_now
    assert cards[2]["id"] in due_now                      # never reviewed

    later = {c["id"] for c in db.due_cards(deck_id, today=today + timedelta(days=3))}
    assert cards[1]["id"] in later
    assert cards[0]["id"] not in later


def test_reset_clears_all_review_state(db):
    material_id = db.upsert_material("notes")
    deck_id = db.save_deck(material_id, CARDS)
    db.rate_card(db.get_cards(deck_id)[0]["id"], "medium")

    db.reset_deck_ratings(deck_id)

    assert db.deck_stats(deck_id)["reviewed"] == 0
    assert all(c["due_date"] is None for c in db.get_cards(deck_id))


# ─── Quiz attempts ────────────────────────────────────────────────────────────

def test_quiz_history_is_newest_first(db):
    material_id = db.upsert_material("notes")
    questions = [{"question": "Q1", "correct_answer": "A"}]
    db.save_quiz_attempt(material_id, questions, {0: "A"}, 4, 10, "Easy")
    db.save_quiz_attempt(material_id, questions, {0: "A"}, 9, 10, "Hard")

    history = db.quiz_history(material_id)
    assert [h["score"] for h in history] == [9, 4]
    assert history[0]["difficulty"] == "Hard"


def test_quiz_history_scoped_to_its_material(db):
    mine = db.upsert_material("my notes")
    other = db.upsert_material("someone else's notes")
    db.save_quiz_attempt(mine, [], {}, 5, 5)

    assert len(db.quiz_history(mine)) == 1
    assert db.quiz_history(other) == []


# ─── Chat ─────────────────────────────────────────────────────────────────────

def test_chat_round_trips_in_openai_message_shape(db):
    material_id = db.upsert_material("notes")
    db.add_chat_message(material_id, "user", "Explain gradient descent")
    db.add_chat_message(material_id, "assistant", "It walks downhill on the loss.")

    assert db.get_chat(material_id) == [
        {"role": "user", "content": "Explain gradient descent"},
        {"role": "assistant", "content": "It walks downhill on the loss."},
    ]


def test_clearing_one_chat_leaves_others_alone(db):
    a = db.upsert_material("notes A")
    b = db.upsert_material("notes B")
    db.add_chat_message(a, "user", "hello from A")
    db.add_chat_message(b, "user", "hello from B")

    db.clear_chat(a)

    assert db.get_chat(a) == []
    assert len(db.get_chat(b)) == 1


# ─── Study plans ──────────────────────────────────────────────────────────────

def test_latest_plan_returns_the_newest(db):
    material_id = db.upsert_material("notes")
    db.save_plan(material_id, {"overview": "old plan"}, "2026-08-10")
    db.save_plan(material_id, {"overview": "new plan"}, "2026-08-15")

    assert db.latest_plan(material_id)["overview"] == "new plan"


def test_latest_plan_is_none_when_nothing_saved(db):
    assert db.latest_plan(db.upsert_material("notes")) is None
