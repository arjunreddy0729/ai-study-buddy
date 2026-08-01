"""
SQLite persistence for AI Study Buddy.

Everything a student generates is keyed to the *study material* it came from,
identified by a SHA-256 hash of the content. Re-upload the same PDF and your
decks, ratings, quiz history, chat, and study plan come back.

Materials are additionally scoped by `owner_key`, an opaque per-visitor token.
On a shared deployment this keeps one student's uploads invisible to everyone
else. It is a privacy boundary between ordinary users, not an authentication
system: anyone holding the token can read that material, so treat it like an
unlisted share link rather than a password.

Deliberately free of Streamlit imports so it can be tested headlessly.
"""

import hashlib
import json
import os
import sqlite3
import threading
from datetime import date, datetime, timedelta

DB_PATH = os.environ.get("STUDY_BUDDY_DB", "study_buddy.db")

# Streamlit reruns can touch the connection from different threads.
_lock = threading.Lock()
_conn = None

# Rating → days until the card is due again. review_count multiplies the
# interval so a card you keep getting right recedes into the distance.
_BASE_INTERVALS = {"hard": 1, "medium": 3, "easy": 7}


SCHEMA = """
CREATE TABLE IF NOT EXISTS materials (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_key     TEXT NOT NULL DEFAULT '',
    content_hash  TEXT NOT NULL,
    title         TEXT NOT NULL,
    content       TEXT NOT NULL,
    created_at    TEXT NOT NULL,
    UNIQUE (owner_key, content_hash)
);

CREATE TABLE IF NOT EXISTS decks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    material_id  INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
    style        TEXT,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cards (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    deck_id        INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
    position       INTEGER NOT NULL,
    front          TEXT NOT NULL,
    back           TEXT NOT NULL,
    rating         TEXT,
    review_count   INTEGER NOT NULL DEFAULT 0,
    last_reviewed  TEXT,
    due_date       TEXT
);

CREATE TABLE IF NOT EXISTS quiz_attempts (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    material_id    INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
    questions_json TEXT NOT NULL,
    answers_json   TEXT NOT NULL,
    score          INTEGER NOT NULL,
    total          INTEGER NOT NULL,
    difficulty     TEXT,
    created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    material_id  INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
    role         TEXT NOT NULL,
    content      TEXT NOT NULL,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS study_plans (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    material_id  INTEGER NOT NULL REFERENCES materials(id) ON DELETE CASCADE,
    plan_json    TEXT NOT NULL,
    exam_date    TEXT,
    created_at   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_cards_deck ON cards(deck_id);
CREATE INDEX IF NOT EXISTS idx_chat_material ON chat_messages(material_id);
CREATE INDEX IF NOT EXISTS idx_quiz_material ON quiz_attempts(material_id);
CREATE INDEX IF NOT EXISTS idx_materials_owner ON materials(owner_key);
"""


def _migrate(conn) -> None:
    """Bring a pre-`owner_key` database up to the current schema.

    Older databases declared content_hash UNIQUE on its own, which both lacks
    the owner column and would wrongly collide across owners, so the table is
    rebuilt rather than patched with ALTER TABLE.
    """
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(materials)")}
    if not columns or "owner_key" in columns:
        return

    conn.executescript(
        """
        ALTER TABLE materials RENAME TO materials_legacy;

        CREATE TABLE materials (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_key     TEXT NOT NULL DEFAULT '',
            content_hash  TEXT NOT NULL,
            title         TEXT NOT NULL,
            content       TEXT NOT NULL,
            created_at    TEXT NOT NULL,
            UNIQUE (owner_key, content_hash)
        );

        INSERT INTO materials (id, owner_key, content_hash, title, content, created_at)
        SELECT id, '', content_hash, title, content, created_at FROM materials_legacy;

        DROP TABLE materials_legacy;
        """
    )
    conn.commit()


def get_conn():
    """Return the process-wide connection, creating the schema on first use."""
    global _conn
    with _lock:
        if _conn is None:
            _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
            _conn.row_factory = sqlite3.Row
            _conn.execute("PRAGMA foreign_keys = ON")
            # Migrate first: SCHEMA's CREATE ... IF NOT EXISTS then fills in
            # any indexes the rebuilt table is missing.
            _migrate(_conn)
            _conn.executescript(SCHEMA)
            _conn.commit()
        return _conn


def reset_connection():
    """Drop the cached connection. Used by tests switching DB_PATH."""
    global _conn
    with _lock:
        if _conn is not None:
            _conn.close()
        _conn = None


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ─── Materials ────────────────────────────────────────────────────────────────

def content_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def upsert_material(content: str, owner_key: str = "", title: str = "") -> int:
    """Store study material, or return the id this owner already has for it."""
    if not content or not content.strip():
        raise ValueError("content must be non-empty")

    digest = content_hash(content)
    conn = get_conn()

    row = conn.execute(
        "SELECT id FROM materials WHERE owner_key = ? AND content_hash = ?",
        (owner_key, digest),
    ).fetchone()
    if row:
        return row["id"]

    if not title:
        # First non-blank line, trimmed — good enough as a human label.
        first_line = next((ln.strip() for ln in content.splitlines() if ln.strip()), "")
        title = (first_line[:60] or "Untitled material")

    cur = conn.execute(
        """INSERT INTO materials (owner_key, content_hash, title, content, created_at)
           VALUES (?, ?, ?, ?, ?)""",
        (owner_key, digest, title, content, _now()),
    )
    conn.commit()
    return cur.lastrowid


def list_materials(owner_key: str = "") -> list[dict]:
    """Materials belonging to this visitor. Never returns anyone else's."""
    conn = get_conn()
    rows = conn.execute(
        """SELECT id, title, created_at FROM materials
           WHERE owner_key = ? ORDER BY created_at DESC""",
        (owner_key,),
    ).fetchall()
    return [dict(r) for r in rows]


def get_material(material_id: int, owner_key: str = "") -> dict | None:
    """Fetch one material, but only if this visitor owns it."""
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM materials WHERE id = ? AND owner_key = ?",
        (material_id, owner_key),
    ).fetchone()
    return dict(row) if row else None


# ─── Decks & cards ────────────────────────────────────────────────────────────

def save_deck(material_id: int, cards: list[dict], style: str = "") -> int:
    """Persist a freshly generated deck. Returns the new deck id."""
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO decks (material_id, style, created_at) VALUES (?, ?, ?)",
        (material_id, style, _now()),
    )
    deck_id = cur.lastrowid

    conn.executemany(
        "INSERT INTO cards (deck_id, position, front, back) VALUES (?, ?, ?, ?)",
        [
            (deck_id, i, c.get("front", ""), c.get("back", ""))
            for i, c in enumerate(cards)
        ],
    )
    conn.commit()
    return deck_id


def latest_deck(material_id: int) -> int | None:
    conn = get_conn()
    row = conn.execute(
        "SELECT id FROM decks WHERE material_id = ? ORDER BY id DESC LIMIT 1",
        (material_id,),
    ).fetchone()
    return row["id"] if row else None


def get_cards(deck_id: int) -> list[dict]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM cards WHERE deck_id = ? ORDER BY position", (deck_id,)
    ).fetchall()
    return [dict(r) for r in rows]


def next_interval(rating: str, review_count: int) -> int:
    """Days until a card rated `rating` for the `review_count`-th time is due.

    Simple SM-2-flavoured schedule: the base interval widens with each
    successful review, and 'hard' always drags the card back to tomorrow.
    """
    base = _BASE_INTERVALS.get(rating, 1)
    if rating == "hard":
        return base
    return base * max(1, review_count)


def rate_card(card_id: int, rating: str, today: date | None = None) -> dict:
    """Record a difficulty rating and schedule the next review."""
    if rating not in _BASE_INTERVALS:
        raise ValueError(f"unknown rating: {rating!r}")

    conn = get_conn()
    row = conn.execute(
        "SELECT review_count FROM cards WHERE id = ?", (card_id,)
    ).fetchone()
    if row is None:
        raise KeyError(f"no card with id {card_id}")

    review_count = row["review_count"] + 1
    today = today or date.today()
    due = today + timedelta(days=next_interval(rating, review_count))

    conn.execute(
        """UPDATE cards
           SET rating = ?, review_count = ?, last_reviewed = ?, due_date = ?
           WHERE id = ?""",
        (rating, review_count, today.isoformat(), due.isoformat(), card_id),
    )
    conn.commit()
    return {"rating": rating, "review_count": review_count, "due_date": due.isoformat()}


def deck_stats(deck_id: int) -> dict:
    """Counts by rating plus how many cards have been reviewed at all."""
    cards = get_cards(deck_id)
    rated = [c for c in cards if c["rating"]]
    return {
        "total": len(cards),
        "reviewed": len(rated),
        "hard": sum(1 for c in rated if c["rating"] == "hard"),
        "medium": sum(1 for c in rated if c["rating"] == "medium"),
        "easy": sum(1 for c in rated if c["rating"] == "easy"),
    }


def due_cards(deck_id: int, today: date | None = None) -> list[dict]:
    """Cards scheduled for review on or before `today` (unrated cards count)."""
    today = (today or date.today()).isoformat()
    conn = get_conn()
    rows = conn.execute(
        """SELECT * FROM cards
           WHERE deck_id = ? AND (due_date IS NULL OR due_date <= ?)
           ORDER BY position""",
        (deck_id, today),
    ).fetchall()
    return [dict(r) for r in rows]


def reset_deck_ratings(deck_id: int) -> None:
    conn = get_conn()
    conn.execute(
        """UPDATE cards
           SET rating = NULL, review_count = 0, last_reviewed = NULL, due_date = NULL
           WHERE deck_id = ?""",
        (deck_id,),
    )
    conn.commit()


# ─── Quiz attempts ────────────────────────────────────────────────────────────

def save_quiz_attempt(
    material_id: int,
    questions: list[dict],
    answers: dict,
    score: int,
    total: int,
    difficulty: str = "",
) -> int:
    conn = get_conn()
    cur = conn.execute(
        """INSERT INTO quiz_attempts
           (material_id, questions_json, answers_json, score, total, difficulty, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            material_id,
            json.dumps(questions),
            json.dumps({str(k): v for k, v in answers.items()}),
            score,
            total,
            difficulty,
            _now(),
        ),
    )
    conn.commit()
    return cur.lastrowid


def quiz_history(material_id: int, limit: int = 10) -> list[dict]:
    conn = get_conn()
    rows = conn.execute(
        """SELECT id, score, total, difficulty, created_at
           FROM quiz_attempts WHERE material_id = ?
           ORDER BY id DESC LIMIT ?""",
        (material_id, limit),
    ).fetchall()
    return [dict(r) for r in rows]


# ─── Chat ─────────────────────────────────────────────────────────────────────

def add_chat_message(material_id: int, role: str, content: str) -> int:
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO chat_messages (material_id, role, content, created_at) VALUES (?, ?, ?, ?)",
        (material_id, role, content, _now()),
    )
    conn.commit()
    return cur.lastrowid


def get_chat(material_id: int) -> list[dict]:
    """Chat history in OpenAI message shape, oldest first."""
    conn = get_conn()
    rows = conn.execute(
        "SELECT role, content FROM chat_messages WHERE material_id = ? ORDER BY id",
        (material_id,),
    ).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in rows]


def clear_chat(material_id: int) -> None:
    conn = get_conn()
    conn.execute("DELETE FROM chat_messages WHERE material_id = ?", (material_id,))
    conn.commit()


# ─── Study plans ──────────────────────────────────────────────────────────────

def save_plan(material_id: int, plan: dict, exam_date: str = "") -> int:
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO study_plans (material_id, plan_json, exam_date, created_at) VALUES (?, ?, ?, ?)",
        (material_id, json.dumps(plan), exam_date, _now()),
    )
    conn.commit()
    return cur.lastrowid


def latest_plan(material_id: int) -> dict | None:
    conn = get_conn()
    row = conn.execute(
        "SELECT plan_json FROM study_plans WHERE material_id = ? ORDER BY id DESC LIMIT 1",
        (material_id,),
    ).fetchone()
    return json.loads(row["plan_json"]) if row else None
