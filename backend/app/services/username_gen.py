"""Generate unique learner login usernames (stored in User.nickname).

Priority:
1. phone last 4 digits
2. name pinyin
3. name pinyin + phone last 4
"""

from __future__ import annotations

import re
from typing import Optional

from sqlmodel import Session, select

from backend.app.models.user import User

_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_DIGITS = re.compile(r"\d+")


def phone_last4(phone: Optional[str]) -> str:
    if not phone:
        return ""
    digits = "".join(_DIGITS.findall(phone))
    if len(digits) < 4:
        return digits
    return digits[-4:]


def name_to_pinyin(display_name: str) -> str:
    raw = (display_name or "").strip()
    if not raw:
        return ""
    # Already latin / digits → normalize
    if re.fullmatch(r"[A-Za-z0-9_\-\s]+", raw):
        return _NON_ALNUM.sub("", raw.lower())

    try:
        from pypinyin import Style, lazy_pinyin
    except ImportError as exc:  # pragma: no cover - dependency required in deploy
        raise RuntimeError(
            "pypinyin is required to generate usernames from Chinese names"
        ) from exc

    parts = lazy_pinyin(raw, style=Style.NORMAL)
    joined = "".join(p.strip().lower() for p in parts if p and p.strip())
    return _NON_ALNUM.sub("", joined)


def _nickname_taken(session: Session, nickname: str, *, exclude_user_id: int | None = None) -> bool:
    stmt = select(User).where(User.nickname == nickname)
    row = session.exec(stmt).first()
    if row is None:
        return False
    if exclude_user_id is not None and row.id == exclude_user_id:
        return False
    return True


def generate_unique_username(
    session: Session,
    *,
    phone: Optional[str],
    display_name: str,
    exclude_user_id: int | None = None,
) -> str:
    last4 = phone_last4(phone)
    pinyin = name_to_pinyin(display_name)

    candidates: list[str] = []
    if last4:
        candidates.append(last4)
    if pinyin:
        candidates.append(pinyin)
    if pinyin and last4:
        candidates.append(f"{pinyin}{last4}")

    # Deduplicate while preserving order
    seen: set[str] = set()
    ordered: list[str] = []
    for c in candidates:
        if c and c not in seen:
            seen.add(c)
            ordered.append(c)

    for candidate in ordered:
        if not _nickname_taken(session, candidate, exclude_user_id=exclude_user_id):
            return candidate

    # Exhausted rule chain — append numeric suffix (still unique, no overwrite).
    base = ordered[-1] if ordered else "student"
    n = 2
    while True:
        candidate = f"{base}{n}"
        if not _nickname_taken(session, candidate, exclude_user_id=exclude_user_id):
            return candidate
        n += 1
