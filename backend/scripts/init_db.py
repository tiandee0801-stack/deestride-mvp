"""Run from project root: backend/.venv/bin/python backend/scripts/init_db.py"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import backend.app.models  # noqa: F401
from backend.app.core.config import get_settings  # noqa: E402
from backend.app.core.database import init_db  # noqa: E402


def _database_kind(database_url: str) -> str:
    if database_url.startswith("sqlite"):
        return "sqlite"
    if database_url.startswith("postgresql") or database_url.startswith("postgres"):
        return "postgresql"
    return "unknown"


def main() -> None:
    init_db()
    kind = _database_kind(get_settings().DATABASE_URL)
    print("db init ok")
    print(f"database type: {kind}")


if __name__ == "__main__":
    main()
