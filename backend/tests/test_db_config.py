"""Connection-string handling for managed Postgres providers."""

import pytest

from app.db import connect_args_for, uses_transaction_pooler

SUPABASE_DIRECT = "postgresql+psycopg://postgres:pw@db.abcdef.supabase.co:5432/postgres"
SUPABASE_SESSION_POOLER = (
    "postgresql+psycopg://postgres.abcdef:pw@aws-0-us-west-1.pooler.supabase.com:5432/postgres"
)
SUPABASE_TRANSACTION_POOLER = (
    "postgresql+psycopg://postgres.abcdef:pw@aws-0-us-west-1.pooler.supabase.com:6543/postgres"
)
LOCAL = "postgresql+psycopg://studybuddy:studybuddy@localhost:5432/studybuddy"


@pytest.mark.parametrize(
    "url,expected",
    [
        (SUPABASE_TRANSACTION_POOLER, True),
        (SUPABASE_SESSION_POOLER, True),
        (SUPABASE_DIRECT, False),
        (LOCAL, False),
    ],
)
def test_pooler_detection(url, expected):
    assert uses_transaction_pooler(url) is expected


def test_prepared_statements_are_disabled_behind_a_pooler():
    """Reusing prepared statements across pooled connections fails at runtime."""
    assert "prepare_threshold" in connect_args_for(SUPABASE_TRANSACTION_POOLER)
    assert connect_args_for(SUPABASE_TRANSACTION_POOLER)["prepare_threshold"] is None


def test_prepared_statements_stay_on_for_a_direct_connection():
    assert "prepare_threshold" not in connect_args_for(SUPABASE_DIRECT)


def test_tls_is_required_for_remote_databases():
    assert connect_args_for(SUPABASE_DIRECT)["sslmode"] == "require"


def test_tls_is_not_forced_for_local_development():
    assert "sslmode" not in connect_args_for(LOCAL)


def test_tls_is_not_forced_for_the_compose_service_host():
    compose = "postgresql+psycopg://studybuddy:pw@db:5432/studybuddy"
    assert "sslmode" not in connect_args_for(compose)


def test_an_explicit_sslmode_is_respected():
    args = connect_args_for(f"{SUPABASE_DIRECT}?sslmode=verify-full")
    assert "sslmode" not in args
