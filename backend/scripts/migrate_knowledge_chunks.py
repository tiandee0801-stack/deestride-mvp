"""Idempotent migration: create knowledge_chunks table if missing.

Run from project root:
  backend/.venv/bin/python backend/scripts/migrate_knowledge_chunks.py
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
CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id INTEGER NOT NULL PRIMARY KEY,
    doc_id INTEGER NOT NULL,
    chunk_text VARCHAR NOT NULL,
    chunk_index INTEGER NOT NULL,
    section_title VARCHAR,
    embedding VARCHAR,
    keywords VARCHAR,
    metadata_json VARCHAR,
    created_at DATETIME NOT NULL,
    updated_at DATETIME NOT NULL,
    FOREIGN KEY(doc_id) REFERENCES knowledge_document (id)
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
    print("migrate knowledge_chunks ok")
    print(db_path)


if __name__ == "__main__":
    main()
