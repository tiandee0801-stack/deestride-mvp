"""Idempotent migration: add user.password column if missing (MVP auth).

Run from project root:
  backend/.venv/bin/python backend/scripts/migrate_user_password.py
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from backend.app.core.config import get_settings  # noqa: E402

_TABLE = "user"
_COLUMN = "password"


def _sqlite_path_from_url(database_url: str) -> Path | None:
    if not database_url.startswith("sqlite"):
        return None
    rest = database_url.removeprefix("sqlite:///")
    if rest.startswith("/"):
        return Path(rest)
    return (_ROOT / rest).resolve()


def _migrate_sqlite(db_path: Path) -> bool:
    conn = sqlite3.connect(db_path)
    try:
        cols = {row[1] for row in conn.execute(f"PRAGMA table_info({_TABLE})").fetchall()}
        if _COLUMN in cols:
            return False
        conn.execute(f'ALTER TABLE "{_TABLE}" ADD COLUMN {_COLUMN} TEXT')
        conn.commit()
        return True
    finally:
        conn.close()


def _migrate_postgresql(database_url: str) -> bool:
    try:
        import psycopg2
    except ImportError as exc:
        raise RuntimeError("psycopg2-binary is required for PostgreSQL migration") from exc

    conn = psycopg2.connect(database_url)
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT 1
                FROM information_schema.columns
                WHERE table_name = %s AND column_name = %s
                """,
                (_TABLE, _COLUMN),
            )
            if cur.fetchone():
                return False
            cur.execute(f'ALTER TABLE "{_TABLE}" ADD COLUMN {_COLUMN} VARCHAR NULL')
        return True
    finally:
        conn.close()


def main() -> None:
    url = get_settings().DATABASE_URL
    if url.startswith("sqlite"):
        db_path = _sqlite_path_from_url(url)
        if db_path is None or not db_path.is_file():
            print("migrate user.password skipped: sqlite db not found")
            return
        added = _migrate_sqlite(db_path)
    elif url.startswith("postgresql") or url.startswith("postgres"):
        added = _migrate_postgresql(url)
    else:
        raise RuntimeError(f"Unsupported DATABASE_URL: {url}")

    if added:
        print("migrate user.password ok: column added")
    else:
        print("migrate user.password ok: column already exists")


if __name__ == "__main__":
    main()
