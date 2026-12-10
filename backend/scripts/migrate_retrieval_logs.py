"""Idempotent migration: create retrieval_logs table if missing.

Run from project root:
  backend/.venv/bin/python backend/scripts/migrate_retrieval_logs.py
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
CREATE TABLE IF NOT EXISTS retrieval_logs (
    id INTEGER NOT NULL PRIMARY KEY,
    user_id INTEGER,
    conversation_id INTEGER,
    query VARCHAR NOT NULL,
    rewritten_query TEXT,
    intent VARCHAR,
    risk_level VARCHAR,
    risk_rule_id INTEGER,
    matched_qa_id INTEGER,
    matched_chunk_ids TEXT,
    similarity_score REAL,
    retrieval_method VARCHAR,
    rerank_scores TEXT,
    final_answer_type VARCHAR,
    answer TEXT,
    feedback TEXT,
    ticket_id INTEGER,
    created_at DATETIME NOT NULL,
    FOREIGN KEY(user_id) REFERENCES user (id),
    FOREIGN KEY(risk_rule_id) REFERENCES risk_rules (id),
    FOREIGN KEY(matched_qa_id) REFERENCES faq (id),
    FOREIGN KEY(ticket_id) REFERENCES risk_ticket (id)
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
    print("migrate retrieval_logs ok")
    print(db_path)


if __name__ == "__main__":
    main()
