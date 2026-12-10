"""Idempotent migration: add MVP columns to knowledge_document if missing.

Run from project root:
  backend/.venv/bin/python backend/scripts/migrate_knowledge_document_fields.py
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from backend.app.core.config import get_settings  # noqa: E402

_TABLE = "knowledge_document"

# (column_name, ALTER TABLE fragment)
_COLUMNS: list[tuple[str, str]] = [
    ("content", "content TEXT"),
    ("doc_type", "doc_type VARCHAR NOT NULL DEFAULT 'general'"),
    ("version", "version INTEGER NOT NULL DEFAULT 1"),
    ("created_by", "created_by VARCHAR"),
]


def _sqlite_path_from_url(database_url: str) -> Path | None:
    if not database_url.startswith("sqlite"):
        return None
    rest = database_url.removeprefix("sqlite:///")
    if rest.startswith("/"):
        return Path(rest)
    return (_ROOT / rest).resolve()


def _existing_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {row[1] for row in rows}


def migrate() -> tuple[Path, list[str]]:
    settings = get_settings()
    db_path = _sqlite_path_from_url(settings.DATABASE_URL)
    if db_path is None:
        raise RuntimeError(f"Unsupported DATABASE_URL for SQLite migration: {settings.DATABASE_URL}")
    if not db_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")

    added: list[str] = []
    conn = sqlite3.connect(db_path)
    try:
        existing = _existing_columns(conn, _TABLE)
        for name, alter_fragment in _COLUMNS:
            if name in existing:
                continue
            conn.execute(f"ALTER TABLE {_TABLE} ADD COLUMN {alter_fragment}")
            added.append(name)
        conn.commit()
    finally:
        conn.close()

    return db_path, added


def main() -> None:
    db_path, added = migrate()
    if added:
        print(f"added columns: {', '.join(added)}")
    else:
        print("no columns added (already up to date)")
    print("migrate knowledge_document fields ok")
    print(db_path)


if __name__ == "__main__":
    main()
