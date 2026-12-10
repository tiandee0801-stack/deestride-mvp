from collections.abc import Generator
from pathlib import Path

from sqlmodel import Session, SQLModel, create_engine

from backend.app.core.config import get_settings

_engine = None


def _ensure_sqlite_parent(url: str) -> None:
    if not url.startswith("sqlite"):
        return
    rest = url.removeprefix("sqlite:///")
    if rest.startswith("/"):
        path = Path(rest)
    else:
        path = (Path.cwd() / rest).resolve()
    if path.suffix.lower() == ".db":
        path.parent.mkdir(parents=True, exist_ok=True)


def get_engine():
    global _engine
    if _engine is not None:
        return _engine
    settings = get_settings()
    url = settings.DATABASE_URL
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    _engine = create_engine(url, connect_args=connect_args)
    return _engine


def init_db() -> None:
    settings = get_settings()
    _ensure_sqlite_parent(settings.DATABASE_URL)
    engine = get_engine()
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    with Session(get_engine()) as session:
        yield session
