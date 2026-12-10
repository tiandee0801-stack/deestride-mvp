from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    __tablename__ = "user"

    id: Optional[int] = Field(default=None, primary_key=True)
    nickname: str = ""
    phone: Optional[str] = None
    # Stored as PBKDF2 hash (see passwords.hash_password). Legacy plaintext may exist.
    password: Optional[str] = None
    # Learners: "student" (preferred) or legacy "user"; coaches: "coach".
    role: str = Field(default="student")
    current_stage: Optional[str] = None
    training_day: int = Field(default=0)
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)
