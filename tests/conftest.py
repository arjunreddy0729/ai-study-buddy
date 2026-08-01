import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import db as db_module


@pytest.fixture
def db(tmp_path):
    """A fresh, isolated SQLite database for each test."""
    db_module.reset_connection()
    db_module.DB_PATH = str(tmp_path / "test.db")
    db_module.get_conn()
    yield db_module
    db_module.reset_connection()
