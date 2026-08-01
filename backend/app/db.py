from collections.abc import Iterator
from urllib.parse import urlsplit

from sqlalchemy import create_engine, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.models import Base

_settings = get_settings()


def uses_transaction_pooler(url: str) -> bool:
    """Whether this URL points at a transaction-mode connection pooler.

    Supabase (Supavisor) and PgBouncer in transaction mode hand a different
    backend connection to each transaction, so server-side prepared statements
    cannot be reused and psycopg must stop creating them.
    """
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    return parts.port == 6543 or "pooler." in host


def connect_args_for(url: str) -> dict:
    """Driver arguments this connection string needs."""
    if not url.startswith("postgresql"):
        return {}

    args: dict = {}
    host = (urlsplit(url).hostname or "").lower()
    is_local = host in {"localhost", "127.0.0.1", "::1"} or host == "db"

    # Managed Postgres requires TLS; be explicit rather than trusting defaults.
    if "sslmode" not in url and not is_local:
        args["sslmode"] = "require"

    if uses_transaction_pooler(url):
        args["prepare_threshold"] = None

    return args


def build_engine(url: str):
    return create_engine(
        url,
        pool_pre_ping=True,
        future=True,
        connect_args=connect_args_for(url),
    )


engine = build_engine(_settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    """Enable pgvector and create any missing tables."""
    try:
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    except ProgrammingError as exc:
        # Some managed providers reserve extension creation for the dashboard.
        raise RuntimeError(
            "Could not enable the pgvector extension. On Supabase, turn on "
            "'vector' under Database → Extensions (or run "
            "'create extension vector;' in the SQL editor), then restart."
        ) from exc

    Base.metadata.create_all(engine)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
