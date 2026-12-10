"""Idempotent migration: create risk_rules table if missing.

Run from project root:
  backend/.venv/bin/python backend/scripts/migrate_risk_rules.py
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from backend.app.core.config import get_settings  # noqa: E402

_CREATE_SQL = """
CREATE TABLE IF NOT EXISTS risk_rules (
    id INTEGER NOT NULL PRIMARY KEY,
    name VARCHAR NOT NULL,
    risk_level VARCHAR NOT NULL,
    trigger_keywords TEXT,
    condition_text TEXT,
    response_template TEXT,
    action VARCHAR NOT NULL DEFAULT 'continue',
    enabled BOOLEAN NOT NULL DEFAULT 1,
    priority INTEGER NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL
);
"""


def _sqlite_path_from_url(database_url: str) -> Path | None:
    if not database_url.startswith("sqlite"):
        return None
    rest = database_url.removeprefix("sqlite:///")
    if rest.startswith("/"):
        return Path(rest)
    return (_ROOT / rest).resolve()


def migrate() -> Path:
    settings = get_settings()
    db_path = _sqlite_path_from_url(settings.DATABASE_URL)
    if db_path is None:
        raise RuntimeError(f"Unsupported DATABASE_URL for SQLite migration: {settings.DATABASE_URL}")
    if not db_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")

    parent = db_path.parent
    parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path)
    try:
        conn.execute(_CREATE_SQL)
        conn.commit()
    finally:
        conn.close()

    return db_path


def main() -> None:
    db_path = migrate()
    print("migrate risk_rules ok")
    print(db_path)


if __name__ == "__main__":
    main()
