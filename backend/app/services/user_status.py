"""Learner dashboard status derived from per-user checkins and assessments."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from sqlmodel import Session, col, select

from backend.app.models.assessment import Assessment
from backend.app.models.checkin import Checkin
from backend.app.models.training_log import TrainingLog
from backend.app.models.user import User

_PENDING_STAGE_VALUES = frozenset({"", "待评估", "未建档"})


def _parse_iso_date(value: str) -> date | None:
    text = (value or "").strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        return None


def _today_iso() -> str:
    return date.today().isoformat()


def compute_consecutive_checkin_days(checkin_dates: set[str], *, today: str | None = None) -> int:
    """Count consecutive calendar days with checkins ending on today."""
    if not checkin_dates:
        return 0
    anchor = _parse_iso_date(today or _today_iso())
    if anchor is None or anchor.isoformat() not in checkin_dates:
        return 0
    count = 0
    cursor = anchor
    while cursor.isoformat() in checkin_dates:
        count += 1
        cursor -= timedelta(days=1)
    return count


def _display_stage(user: User, *, has_assessment: bool) -> str:
    stage = (user.current_stage or "").strip()
    if not has_assessment or stage in _PENDING_STAGE_VALUES:
        return "待评估"
    return stage or "待评估"


def build_user_status(session: Session, user_id: int) -> dict[str, object]:
    user = session.get(User, user_id)
    if user is None:
        raise ValueError("user not found")

    checkins = list(
        session.exec(
            select(Checkin)
            .where(Checkin.user_id == user_id)
            .order_by(col(Checkin.checkin_date).desc(), col(Checkin.created_at).desc(), col(Checkin.id).desc())
        ).all()
    )
    checkin_dates = {
        d
        for row in checkins
        if (d := (row.checkin_date or "").strip())
    }
    today = _today_iso()
    today_checked_in = today in checkin_dates
    consecutive_days = compute_consecutive_checkin_days(checkin_dates, today=today)

    latest_checkin = checkins[0] if checkins else None
    latest_pain_score = latest_checkin.pain_score if latest_checkin else None
    latest_checkin_date = (
        latest_checkin.checkin_date if latest_checkin and latest_checkin.checkin_date else None
    )

    has_assessment = session.exec(
        select(Assessment.id).where(Assessment.user_id == user_id).limit(1)
    ).first() is not None

    total_training_logs = len(
        list(
            session.exec(select(TrainingLog).where(TrainingLog.user_id == user_id)).all()
        )
    )

    return {
        "user_id": user_id,
        "today_checked_in": today_checked_in,
        "current_stage": _display_stage(user, has_assessment=has_assessment),
        "consecutive_days": consecutive_days,
        "latest_pain_score": latest_pain_score,
        "latest_checkin_date": latest_checkin_date,
        "has_assessment": has_assessment,
        "total_checkins": len(checkins),
        "total_training_logs": total_training_logs,
    }
