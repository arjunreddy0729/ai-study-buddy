# 📚 AI Study Buddy — Intelligent Study Assistant

An AI-powered study tool that transforms lecture notes and PDFs into summaries, flashcards, quizzes, and interactive Q&A — helping students study smarter with active recall and AI-generated explanations.

![Python](https://img.shields.io/badge/Python-3.8+-blue?style=flat-square&logo=python)
![Streamlit](https://img.shields.io/badge/Streamlit-1.30+-red?style=flat-square&logo=streamlit)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o--mini-green?style=flat-square&logo=openai)

## Problem Statement

Students spend hours re-reading notes — one of the least effective study methods. Research shows **active recall** (flashcards, self-testing) and **elaborative interrogation** (asking "why" and "how") are far more effective. This app automates these techniques using AI.

## Features

| Feature | Description |
|---------|------------|
| 📝 **Smart Summarizer** | Condense notes with adjustable detail levels and focus areas |
| 🃏 **Flashcard Generator** | Auto-create Q&A flashcards with flip-card UI, difficulty rating, and Anki/Quizlet-compatible CSV export |
| ❓ **Quiz Generator** | MCQ & True/False with difficulty control, auto-scoring, explanations, and attempt history |
| 💬 **AI Tutor Chat** | Ask follow-up questions, get analogies, and have concepts explained |
| 📅 **Study Plan** | Day-by-day schedule built around spaced repetition and your exam date |

### Spaced repetition

Rating a card schedules its next review: **hard** → tomorrow, **medium** → 3 days, **easy** → 7 days, with the interval widening on each successful review. Progress is stored in SQLite, so closing the tab doesn't reset your deck.

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Frontend | Streamlit (multi-page app) |
| AI Model | OpenAI GPT-4o-mini |
| Persistence | SQLite (decks, ratings, quiz history, chat, plans) |
| PDF Processing | PyPDF2 |
| Testing | pytest + Streamlit `AppTest` |
| Language | Python 3.8+ |

## Architecture

```
User Input (PDF / TXT / Paste)
         ↓
   Text Extraction (PyPDF2)
         ↓
   Content Preprocessing (chunking, truncation)
         ↓
   ┌────────────┬──────────────┬──────────────┬──────────────┬─────────────┐
   │ Summarizer │  Flashcards  │   Quiz Gen   │   AI Chat    │ Study Plan  │
   │  (prose)   │ (JSON→cards) │ (JSON→form)  │ (multi-turn) │ (JSON→cal)  │
   └────────────┴──────────────┴──────────────┴──────────────┴─────────────┘
         ↓             ↓              ↓              ↓              ↓
   Markdown       Flip-card UI   Scored quiz    Chat interface   Schedule
                        ↓              ↓              ↓              ↓
   ┌───────────────────────────────────────────────────────────────────────┐
   │  SQLite (db.py) — keyed by visitor token + SHA-256 content hash       │
   │  decks · cards+due dates · quiz_attempts · chat_messages · plans      │
   └───────────────────────────────────────────────────────────────────────┘
```

Re-upload the same PDF and the app recognizes it by content hash, restoring your deck, ratings, review schedule, quiz history, chat, and plan.

### Privacy on a shared deployment

Materials are scoped to an opaque per-visitor token, so one student's uploads never appear in another's "Resume a previous session" list — two people uploading the same textbook get independent decks. The token is held in session state and mirrored into the URL as `?s=` so a refresh or bookmark returns to the same work.

This is a privacy boundary between ordinary users, not authentication: anyone holding the link can read that material. Treat it like an unlisted share link. Personal API keys are never persisted — they live in session state only.

## Running It

### 1. Get an OpenAI API key

Sign up at [platform.openai.com](https://platform.openai.com) and create a key. It starts with `sk-`.

### 2. Clone and install

```bash
git clone https://github.com/arjunreddy0729/ai-study-buddy.git
```

```bash
cd ai-study-buddy && python3 -m venv .venv && source .venv/bin/activate
```

```bash
pip install -r requirements.txt
```

### 3. Start the app

```bash
streamlit run Home.py
```

It opens at `http://localhost:8501`.

### 4. Supply the key

Either paste it into the sidebar on the Home page, or — to avoid re-entering it every session — create `.streamlit/secrets.toml`:

```toml
[openai]
api_key = "sk-your-key-here"
```

That file is gitignored and must never be committed.

### 5. Use it

Upload a PDF or paste notes on any tool page, then generate summaries, flashcards, quizzes, or a study plan. Progress saves automatically — returning later, pick your material from the **Resume a previous session** dropdown.

The database is created on first run as `study_buddy.db` in the project directory. Override the location with `STUDY_BUDDY_DB=/path/to/db`.

## Tests

```bash
pip install -r requirements-dev.txt && pytest
```

50 tests covering the persistence layer (material dedup, review scheduling, deck stats, quiz history, visitor isolation, legacy-schema migration) and full page renders via Streamlit's `AppTest` — including regression tests for the empty-topics and missing-day-number crashes. CI runs the suite on Python 3.11 and 3.12, boots the app to check it serves healthy, and builds the Docker image.

## Deployment

### Docker (recommended — data persists)

```bash
docker compose up --build
```

The named volume keeps decks and review schedules across restarts. The container runs as a non-root user and exposes a healthcheck on `/_stcore/health`.

### Streamlit Community Cloud

Push to GitHub, then at [share.streamlit.io](https://share.streamlit.io) point a new app at `Home.py`. Each visitor supplies their own OpenAI key in the sidebar, so no secrets are required. Note that Community Cloud storage is ephemeral — `study_buddy.db` resets whenever the container recycles, so use the Docker path if durable history matters.

## Project Structure

```
ai-study-buddy/
├── Home.py                    # Landing page with feature overview
├── utils.py                   # Shared utilities (PDF extraction, OpenAI calls)
├── db.py                      # SQLite persistence + spaced-repetition scheduling
├── pages/
│   ├── 1_📝_Summarizer.py    # Smart summary generation
│   ├── 2_🃏_Flashcards.py    # Flashcard generator with flip UI
│   ├── 3_❓_Quiz_Me.py       # Quiz generator with auto-scoring
│   ├── 4_💬_Ask_AI.py        # Interactive AI tutor chat
│   └── 5_📅_Study_Plan.py    # Spaced-repetition study schedule
├── tests/                     # pytest suite (db + page rendering)
├── .github/workflows/ci.yml   # Tests, boot check, Docker build
├── .streamlit/config.toml     # Theme and server config
├── Dockerfile
├── docker-compose.yml
├── pytest.ini
├── requirements.txt
├── requirements-dev.txt
├── .gitignore
└── README.md
```

## Usage Examples

1. **Before an exam** — Upload lecture slides PDF → generate quiz → test yourself
2. **While reading** — Paste textbook section → create flashcards → use spaced repetition
3. **Confused about a concept** — Upload notes → ask AI tutor to explain with analogies
4. **Quick review** — Upload notes → get a brief summary of key points

## Author

**Kadari Arjun Reddy** — [GitHub](https://github.com/arjunreddy0729) · [LinkedIn](https://linkedin.com/in/arjun-reddy-95ba4934a) · [Portfolio](https://portfolio-five-mu-uqg1xqnq7l.vercel.app/)
