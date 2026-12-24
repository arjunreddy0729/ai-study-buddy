# Study Buddy

A retrieval-augmented study assistant. Upload your lecture notes and get answers that
cite the exact passages they came from, flashcards that schedule their own review,
quizzes drawn from your syllabus, and a revision plan built around your exam date.

**[Live demo](https://ai-study-buddy-three-psi.vercel.app)**

![Python](https://img.shields.io/badge/Python-3.12-blue?style=flat-square&logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688?style=flat-square&logo=fastapi)
![Next.js](https://img.shields.io/badge/Next.js-16-black?style=flat-square&logo=nextdotjs)
![Postgres](https://img.shields.io/badge/Postgres-16%20+%20pgvector-336791?style=flat-square&logo=postgresql)
![LangChain](https://img.shields.io/badge/LangChain-1.3-1c3c3c?style=flat-square)

## The problem

Asking a general chatbot about your coursework has two failure modes: it answers from
the public internet rather than your syllabus, and it cannot tell you where an answer
came from. Neither is much use the night before an exam, when what you need is the
version your lecturer taught and a way to check it.

Study Buddy only ever answers from material you uploaded. Every response carries the
passages and page numbers behind it, and when your notes do not cover something it says
so instead of filling the gap with plausible invention.

## How retrieval works

Uploaded files are split into overlapping passages, embedded once, and stored in
Postgres with pgvector. Each request embeds the query, pulls the closest passages by
cosine distance, and sends only those to the model.

```
PDF / TXT
    │
    ├── pypdf extraction, page numbers preserved
    ├── RecursiveCharacterTextSplitter  (1000 chars, 150 overlap)
    ├── text-embedding-3-small  →  1536-dim vectors
    └── Postgres + pgvector, HNSW index (cosine)
                    │
    ┌───────────────┴────────────────┐
    │                                │
  question                    whole-document tasks
    │                                │
 embed query                   even positional sample
 top-k nearest                 across the document
    │                                │
    └───────────────┬────────────────┘
                    │
              gpt-4o-mini
                    │
     answer + [n] citations → pages
```

Two retrieval strategies, because they answer different needs. A question uses nearest-
neighbour search. Summaries and study plans sample evenly across the document instead,
since a single query would bias them toward one section.

This is also why page count stops mattering: a three-hundred-page textbook and a
one-page handout both send roughly the same number of tokens to the model.

## Accounts and cost control

There is no API key to paste. The key lives server-side, which means the operator pays
for inference — so every account carries a daily token budget, and requests are refused
with `429` once it is spent. Token usage is recorded per user per day with an atomic
upsert, so parallel requests cannot lose counts.

Passwords are hashed with bcrypt. Sessions are JWTs. Documents are owned by the user who
uploaded them, and asking for someone else's returns `404` rather than `403`, so the API
never confirms that another user's document exists.

## Stack

| Layer | Choice |
|---|---|
| Frontend | Next.js 16 (App Router), TypeScript, Tailwind 4 |
| Backend | FastAPI, SQLAlchemy 2.0, Pydantic v2 |
| Retrieval | LangChain, OpenAI embeddings, pgvector (HNSW) |
| Database | Postgres 16 |
| Auth | bcrypt + JWT |
| Tests | pytest against real Postgres |
| Deploy | Docker Compose, non-root containers |

## Running it

You need Docker, and an OpenAI API key.

### 1. Configure

```bash
cp .env.example .env
```

Open `.env` and set two values. Generate the signing secret with:

```bash
openssl rand -hex 32
```

Put that in `JWT_SECRET`, and your OpenAI key in `OPENAI_API_KEY`. Compose refuses to
start if either is missing.

### 2. Start

```bash
docker compose up --build
```

The frontend is at `http://localhost:3000`, the API at `http://localhost:8000`, and
interactive API docs at `http://localhost:8000/docs`.

### 3. Use it

Create an account, upload a PDF, and the study tools unlock once indexing finishes.

## Using Supabase (or Neon) instead of local Postgres

The app talks to Supabase as ordinary Postgres over SQLAlchemy — it does not use
the Supabase client SDK, so the Project URL and publishable/anon key are not used
and do not need to be set anywhere.

**1. Enable pgvector.** In the Supabase dashboard: Database → Extensions → search
`vector` → enable. (Or run `create extension vector;` in the SQL editor.) The app
refuses to start with a clear message if this is missing.

**2. Take the pooler connection string.** Connect → *Connection string* → **Session
pooler**, not the direct connection. Supabase's direct host resolves over IPv6
only unless you buy the IPv4 add-on, so the direct string fails from most
networks and from CI.

**3. Adapt it for this app.** Copy the URI Supabase shows you — do not retype the
host from memory or from an example. Pooler hostnames differ per project and a
wrong one fails with `ENOTFOUND tenant/user ... not found`.

Make exactly two edits to what you copied:

- `postgresql://` → `postgresql+psycopg://` (SQLAlchemy needs the driver named)
- replace `[YOUR-PASSWORD]` with your database password

Then put it in `.env` as `DATABASE_URL=...`.

TLS and pooler quirks are handled automatically: remote hosts get `sslmode=require`,
and pooled connections disable server-side prepared statements, which otherwise
break when Supavisor hands each transaction a different backend.

Neon works the same way — enable `vector`, take the pooled connection string, and
swap in the `+psycopg` driver.

### Applying a changed .env

Environment variables are fixed when a container is created, so `docker compose
restart` keeps the old values. Recreate instead:

```bash
docker compose up -d backend
```

## Local development

Run Postgres in Docker and the two apps on the host, so both reload on save.

```bash
docker compose up db
```

Set up the backend:

```bash
cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt
```

Run it:

```bash
DATABASE_URL=postgresql+psycopg://studybuddy:studybuddy@localhost:5432/studybuddy JWT_SECRET=dev-secret OPENAI_API_KEY=sk-... uvicorn app.main:app --reload
```

And the frontend:

```bash
cd frontend && npm install && npm run dev
```

## Tests

```bash
cd backend && pytest
```

100 tests covering authentication (hashing, token expiry, identical errors for unknown
accounts and wrong passwords), document ownership, chunking and retrieval ranking,
citation mapping, quota accounting, spaced-repetition scheduling, and the full study
flow with the model stubbed, plus connection handling for pooled managed Postgres.
They run against a real Postgres with pgvector rather than an in-memory substitute, so
vector queries and constraints are genuinely exercised.

CI additionally typechecks and builds the frontend and builds both images.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | local Postgres | Any Postgres with pgvector — Supabase and Neon both work unchanged |
| `OPENAI_API_KEY` | — | Required |
| `JWT_SECRET` | — | Required; at least 32 characters in production |
| `ENVIRONMENT` | `development` | Set to `production` to enforce startup safety checks |
| `DAILY_TOKEN_QUOTA` | `200000` | Per-user daily token budget |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated; wildcards rejected in production |
| `RETRIEVAL_K` | `6` | Passages retrieved per question |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `1000` / `150` | Splitting behaviour |

With `ENVIRONMENT=production` the app refuses to start on a default or short
`JWT_SECRET`, a missing API key, or wildcard CORS — the misconfigurations that are
easiest to ship by accident.

## Structure

```
backend/
  app/
    main.py            FastAPI app, CORS, lifespan
    config.py          Settings and production safety checks
    models.py          SQLAlchemy models, pgvector column, HNSW index
    schemas.py         Request and response contracts
    security.py        bcrypt hashing, JWT encode/decode
    deps.py            Auth and document-ownership dependencies
    routers/           auth, documents, chat, cards, study
    services/
      ingest.py        Extract, split, embed, store
      rag.py           Retrieval, citation mapping, JSON recovery
      generate.py      Cards, quizzes, summaries, plans
      quota.py         Per-user daily token accounting
      scheduling.py    Spaced-repetition intervals
  tests/               100 tests against real Postgres
frontend/
  src/
    app/               Landing, auth, library, document workspace
    components/        Shell, tabs, citations, markdown
    lib/               Typed API client, auth context, shared types
```

## Known limits

Honest about what this is not:

- **Ingestion is synchronous.** A large PDF holds the request open while it embeds. A job
  queue is the right fix; it is not there yet.
- **Scanned PDFs need OCR first.** Extraction only reads embedded text, and says so
  rather than indexing an empty document.
- **No answer-quality evaluation.** Grounding and citations make answers checkable, but
  there is no automated measure of how good they are.
- **Schema is created on startup.** Fine at this size; a real migration tool is the next
  step before the schema changes under live data.

## Author

**Kadari Arjun Reddy** · [GitHub](https://github.com/arjunreddy0729) · [LinkedIn](https://www.linkedin.com/in/arjunreddykadari) · [Portfolio](https://arjunreddykadari.dev)
