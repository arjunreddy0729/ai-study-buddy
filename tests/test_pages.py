"""End-to-end page tests using Streamlit's AppTest runner.

These cover the render-time crashes that unit tests can't see: a page that
throws while drawing is the difference between a working demo and a stack
trace in front of an interviewer.
"""

import pytest
from streamlit.testing.v1 import AppTest

FLASHCARDS_PAGE = "pages/2_🃏_Flashcards.py"
STUDY_PLAN_PAGE = "pages/5_📅_Study_Plan.py"
QUIZ_PAGE = "pages/3_❓_Quiz_Me.py"

MATERIAL = "Photosynthesis\nPlants convert light into chemical energy."
OWNER = "test-visitor-token"

CARDS = [
    {"front": "What is chlorophyll?", "back": "The pigment that absorbs light."},
    {"front": "Where does it happen?", "back": "In the chloroplasts."},
]


RESUME_NEW = "➕ New material"


def run_page(path, material_id=None, timeout=30, **session):
    """Run a page as if the student had resumed their saved material.

    Mirrors what a returning student actually does: pick the saved material
    out of the "Resume a previous session" dropdown, which is what restores
    the persisted decks, plans, and history.
    """
    at = AppTest.from_file(path, default_timeout=timeout)
    at.session_state["owner_key"] = OWNER
    at.session_state["study_material"] = MATERIAL
    if material_id is not None:
        at.session_state["material_id"] = material_id
    for key, value in session.items():
        at.session_state[key] = value
    at.run()

    if at.selectbox and at.selectbox[0].options[0] == RESUME_NEW:
        at.selectbox[0].select(at.selectbox[0].options[1]).run()

    return at


def assert_no_exception(at):
    assert not at.exception, f"page raised: {[e.value for e in at.exception]}"


# ─── Flashcards ───────────────────────────────────────────────────────────────

def test_flashcards_page_renders_with_no_saved_deck(db):
    material_id = db.upsert_material(MATERIAL, OWNER)
    assert_no_exception(run_page(FLASHCARDS_PAGE, material_id))


def test_flashcards_page_restores_a_saved_deck(db):
    """The refresh bug: a saved deck must come back without regenerating."""
    material_id = db.upsert_material(MATERIAL, OWNER)
    db.save_deck(material_id, CARDS)

    at = run_page(FLASHCARDS_PAGE, material_id)

    assert_no_exception(at)
    body = " ".join(m.value for m in at.markdown)
    assert "chlorophyll" in body
    assert "2 Flashcards" in body


def test_flashcards_page_shows_saved_ratings(db):
    material_id = db.upsert_material(MATERIAL, OWNER)
    deck_id = db.save_deck(material_id, CARDS)
    db.rate_card(db.get_cards(deck_id)[0]["id"], "hard")

    at = run_page(FLASHCARDS_PAGE, material_id)

    assert_no_exception(at)
    captions = " ".join(c.value for c in at.caption)
    assert "Hard" in captions
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["Reviewed"] == "1/2"


def test_flashcards_page_survives_a_stale_card_index(db):
    """card_index left over from a longer deck must not IndexError."""
    material_id = db.upsert_material(MATERIAL, OWNER)
    db.save_deck(material_id, CARDS)

    assert_no_exception(run_page(FLASHCARDS_PAGE, material_id, card_index=99))


def test_one_visitor_cannot_see_another_visitors_uploads(db):
    """On a shared deployment the resume dropdown must stay private."""
    db.upsert_material("Alice's private lecture notes", "alice-token")

    at = AppTest.from_file(FLASHCARDS_PAGE, default_timeout=30)
    at.session_state["owner_key"] = "bob-token"
    at.run()

    assert_no_exception(at)
    offered = [option for box in at.selectbox for option in box.options]
    assert not any("Alice" in option for option in offered)


# ─── Study plan ───────────────────────────────────────────────────────────────

def test_study_plan_page_renders_with_no_saved_plan(db):
    material_id = db.upsert_material(MATERIAL, OWNER)
    assert_no_exception(run_page(STUDY_PLAN_PAGE, material_id))


def test_study_plan_page_restores_a_saved_plan(db):
    material_id = db.upsert_material(MATERIAL, OWNER)
    db.save_plan(
        material_id,
        {
            "overview": "Two days of active recall",
            "topics": ["Light reactions", "Calvin cycle"],
            "days": [
                {
                    "day": 1,
                    "focus": "Light reactions",
                    "tasks": [{"time": "30 min", "activity": "Read chapter 4", "type": "reading"}],
                    "tip": "Draw the diagram from memory",
                }
            ],
            "final_tips": ["Sleep before the exam"],
        },
    )

    at = run_page(STUDY_PLAN_PAGE, material_id)

    assert_no_exception(at)
    body = " ".join(m.value for m in at.markdown)
    assert "Light reactions" in body


def test_study_plan_page_handles_empty_topics_list(db):
    """st.columns(0) used to blow up the whole page."""
    material_id = db.upsert_material(MATERIAL, OWNER)
    db.save_plan(material_id, {"overview": "Cram", "topics": [], "days": []})

    assert_no_exception(run_page(STUDY_PLAN_PAGE, material_id))


def test_study_plan_page_handles_days_missing_the_day_number(db):
    """A day without a "day" key used to raise TypeError comparing str to int."""
    material_id = db.upsert_material(MATERIAL, OWNER)
    db.save_plan(
        material_id,
        {
            "overview": "Cram",
            "days": [
                {"focus": "Everything", "tasks": [{"time": "1 hr", "activity": "Review"}]},
                {"focus": "Practice", "tasks": []},
            ],
        },
    )

    at = run_page(STUDY_PLAN_PAGE, material_id)

    assert_no_exception(at)
    # Missing day numbers fall back to position, not "?"
    labels = " ".join(e.label for e in at.expander)
    assert "Day 1" in labels and "Day 2" in labels


# ─── Quiz ─────────────────────────────────────────────────────────────────────

def test_quiz_page_renders_with_no_history(db):
    material_id = db.upsert_material(MATERIAL, OWNER)
    assert_no_exception(run_page(QUIZ_PAGE, material_id))


def test_quiz_page_shows_past_attempts(db):
    material_id = db.upsert_material(MATERIAL, OWNER)
    db.save_quiz_attempt(material_id, [{"question": "Q"}], {0: "A"}, 8, 10, "Medium")

    at = run_page(QUIZ_PAGE, material_id)

    assert_no_exception(at)
    body = " ".join(m.value for m in at.markdown)
    assert "8/10" in body and "80%" in body
