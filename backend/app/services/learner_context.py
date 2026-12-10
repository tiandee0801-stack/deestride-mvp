"""Read-only learner context for intent-aware Q&A (backend internal only)."""

from __future__ import annotations

import re
from typing import Any

from sqlmodel import Session, col, select

from backend.app.models.camps import CampEnrollment, LearnerDossier
from backend.app.models.assessment import Assessment
from backend.app.models.checkin import Checkin
from backend.app.models.coach_reply import CoachReply
from backend.app.models.knowledge import TrainingContent
from backend.app.models.training_log import TrainingLog
from backend.app.models.user import User

_TODAY_PLAN_UNAVAILABLE_SUMMARY = "当前系统没有找到明确的今日训练安排。"

_EARLY_STAGE_MARKERS: tuple[str, ...] = (
    "基础恢复",
    "早期",
    "阶段1",
    "recover",
    "恢复初期",
)

_NEGATION_PREFIXES: tuple[str, ...] = (
    "没有明显",
    "无明显",
    "没有",
    "不曾",
    "不算",
    "不太",
    "未",
    "无",
    "不",
    "没",
)

_SWELLING_WORSENING_VALUES: frozenset[str] = frozenset(
    {"increased", "worse", "worsened", "加重", "恶化", "更明显"}
)

_INSTABILITY_RISK_VALUES: frozenset[str] = frozenset(
    {
        "明显不稳",
        "踩不住",
        "踩不住地",
        "无法负重",
        "obvious",
        "severe",
        "严重不稳",
    }
)

_CHECKIN_RISK_LEVELS: frozenset[str] = frozenset({"high", "emergency"})

_CONTEXT_RISK_KEYWORDS: tuple[str, ...] = (
    "麻木",
    "踩不住地",
    "踩不住",
    "无法负重",
    "不能踩地",
    "走不了路",
    "肿胀加重",
    "越来越肿",
    "肿得厉害",
    "训练后更肿",
    "明显不稳",
    "感觉撑不住",
    "容易再次崴",
)

_CONTEXT_RISK_COLLOQUIAL: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(r"疼痛.{0,4}(加重|增加|加剧)|越来越疼|更疼了|疼痛加剧"),
        "疼痛明显加重",
    ),
    (
        re.compile(
            r"肿了|越来越肿|更肿了|肿得厉害|肿胀明显|训练后更肿|训练后肿了|肿胀.{0,4}加重"
        ),
        "肿胀加重",
    ),
)


def _row_to_dict(row: Any, fields: tuple[str, ...]) -> dict[str, Any]:
    return {name: getattr(row, name, None) for name in fields}


def _context_window_is_negated(text: str, start: int) -> bool:
    window = text[max(0, start - 8):start]
    return any(window.endswith(prefix) for prefix in _NEGATION_PREFIXES)


def _keyword_occurrence_is_negated(text: str, keyword: str) -> bool:
    idx = 0
    found_positive = False
    while True:
        pos = text.find(keyword, idx)
        if pos == -1:
            break
        if not _context_window_is_negated(text, pos):
            found_positive = True
            break
        idx = pos + 1
    return not found_positive


def _colloquial_match_is_negated(text: str, match: re.Match[str]) -> bool:
    if _context_window_is_negated(text, match.start()):
        return True
    matched = match.group(0)
    return bool(re.search(r"[无未没不没有]", matched))


def _extract_context_risk_phrases(text: str) -> list[str]:
    """Extract only explicit positive risk phrases from free text for detect_risk."""
    normalized = (text or "").strip()
    if not normalized:
        return []

    phrases: list[str] = []
    seen: set[str] = set()

    for keyword in _CONTEXT_RISK_KEYWORDS:
        if keyword not in normalized:
            continue
        if _keyword_occurrence_is_negated(normalized, keyword):
            continue
        snippet = f"最近反馈提及{keyword}"
        if snippet not in seen:
            seen.add(snippet)
            phrases.append(snippet)

    for pattern, label in _CONTEXT_RISK_COLLOQUIAL:
        for match in pattern.finditer(normalized):
            if _colloquial_match_is_negated(normalized, match):
                continue
            snippet = f"最近反馈提及{label}"
            if snippet not in seen:
                seen.add(snippet)
                phrases.append(snippet)

    return phrases


def _pain_increase_is_significant(pain_before: Any, pain_after: Any) -> bool:
    if not isinstance(pain_after, int):
        return False
    if pain_after >= 6:
        return True
    if isinstance(pain_before, int) and pain_after - pain_before >= 2:
        return True
    return False


def _build_structured_context_risk_signals(
    *,
    latest_checkin: dict[str, Any] | None,
    latest_training_log: dict[str, Any] | None,
    latest_assessment: dict[str, Any] | None,
) -> list[str]:
    parts: list[str] = []

    if latest_checkin:
        risk_level = str(latest_checkin.get("risk_level") or "").strip().lower()
        if risk_level in _CHECKIN_RISK_LEVELS:
            parts.append(f"最近打卡风险等级：{risk_level}")

    if latest_training_log:
        pain_before = latest_training_log.get("pain_before")
        pain_after = latest_training_log.get("pain_after")
        if _pain_increase_is_significant(pain_before, pain_after):
            parts.append(f"最近训练后疼痛明显上升：{pain_before} -> {pain_after}")

        swelling = str(latest_training_log.get("swelling_change") or "").strip().lower()
        if swelling in _SWELLING_WORSENING_VALUES:
            parts.append("最近训练肿胀加重")

        instability = str(latest_training_log.get("instability_status") or "").strip()
        if instability in _INSTABILITY_RISK_VALUES:
            parts.append(f"最近训练稳定性异常：{instability}")

    if latest_assessment and latest_assessment.get("risk_flag"):
        parts.append("最近自测评估标记存在风险信号。")

    return parts


def _build_risk_text_for_rules(
    *,
    latest_checkin: dict[str, Any] | None,
    latest_training_log: dict[str, Any] | None,
    latest_assessment: dict[str, Any] | None,
) -> str:
    parts = _build_structured_context_risk_signals(
        latest_checkin=latest_checkin,
        latest_training_log=latest_training_log,
        latest_assessment=latest_assessment,
    )

    for source in (
        (latest_checkin or {}).get("note"),
        (latest_training_log or {}).get("content"),
    ):
        parts.extend(_extract_context_risk_phrases(str(source or "")))

    return "\n".join(dict.fromkeys(parts))


def _collect_missing_fields(
    *,
    current_stage: str | None,
    latest_checkin: dict[str, Any] | None,
    latest_training_log: dict[str, Any] | None,
    latest_coach_reply: dict[str, Any] | None,
) -> list[str]:
    missing: list[str] = []
    if not current_stage:
        missing.append("current_stage")
    if latest_checkin is None:
        missing.append("latest_checkin")
    if latest_training_log is None:
        missing.append("latest_training_log")
    if latest_coach_reply is None:
        missing.append("latest_coach_reply")
    missing.append("today_plan")
    return missing


def get_learner_context(session: Session, user_id: int | None) -> dict[str, Any]:
    """Load read-only learner context for backend intent policies."""
    if user_id is None:
        user = None
    else:
        user = session.get(User, user_id)
    if user is None:
        return {
            "context_available": False,
            "current_stage": None,
            "training_day": None,
            "latest_checkin": None,
            "latest_training_log": None,
            "latest_assessment": None,
            "latest_coach_reply": None,
            "stage_training_content": [],
            "today_plan_available": False,
            "today_plan_summary": _TODAY_PLAN_UNAVAILABLE_SUMMARY,
            "missing_fields": [
                "user",
                "current_stage",
                "latest_checkin",
                "latest_training_log",
                "latest_coach_reply",
                "today_plan",
            ],
            "risk_text_for_rules": "",
        }

    latest_checkin_row = session.exec(
        select(Checkin)
        .where(Checkin.user_id == user_id)
        .order_by(col(Checkin.created_at).desc(), col(Checkin.id).desc())
    ).first()
    latest_training_log_row = session.exec(
        select(TrainingLog)
        .where(TrainingLog.user_id == user_id)
        .order_by(col(TrainingLog.created_at).desc(), col(TrainingLog.id).desc())
    ).first()
    latest_assessment_row = session.exec(
        select(Assessment)
        .where(Assessment.user_id == user_id)
        .order_by(col(Assessment.created_at).desc(), col(Assessment.id).desc())
    ).first()
    latest_coach_reply_row = session.exec(
        select(CoachReply)
        .where(CoachReply.user_id == user_id)
        .order_by(col(CoachReply.created_at).desc(), col(CoachReply.id).desc())
    ).first()

    current_stage = (user.current_stage or "").strip() or None
    dossier = session.get(LearnerDossier, user_id)
    service_camp = None
    if dossier and dossier.training_clearance is True:
        for camp in ("return_to_sport", "rebuild", "foundation"):
            enrollment = session.get(CampEnrollment, (user_id, camp))
            if enrollment and enrollment.state in ("passed", "active"):
                service_camp = camp
                break
    stage_training_content: list[dict[str, Any]] = []
    if current_stage:
        content_rows = session.exec(
            select(TrainingContent)
            .where(TrainingContent.enabled == True)  # noqa: E712
            .where(TrainingContent.stage == current_stage)
            .order_by(col(TrainingContent.sort_order).asc(), col(TrainingContent.id).asc())
        ).all()
        for row in content_rows[:3]:
            stage_training_content.append(
                {
                    "title": row.title,
                    "content": row.content,
                    "stage": row.stage,
                }
            )

    latest_checkin = (
        _row_to_dict(
            latest_checkin_row,
            ("pain_score", "mood", "note", "risk_level", "training_day", "checkin_date"),
        )
        if latest_checkin_row
        else None
    )
    latest_training_log = (
        _row_to_dict(
            latest_training_log_row,
            (
                "title",
                "pain_before",
                "pain_after",
                "swelling_change",
                "instability_status",
                "completion_status",
                "stage",
                "content",
            ),
        )
        if latest_training_log_row
        else None
    )
    latest_assessment = (
        _row_to_dict(
            latest_assessment_row,
            ("assessment_type", "score", "result_summary", "risk_flag"),
        )
        if latest_assessment_row
        else None
    )
    latest_coach_reply = (
        _row_to_dict(
            latest_coach_reply_row,
            ("content", "coach_name", "related_type"),
        )
        if latest_coach_reply_row
        else None
    )

    missing_fields = _collect_missing_fields(
        current_stage=current_stage,
        latest_checkin=latest_checkin,
        latest_training_log=latest_training_log,
        latest_coach_reply=latest_coach_reply,
    )
    context_available = bool(
        dossier or current_stage
        or latest_checkin
        or latest_training_log
        or latest_coach_reply
        or latest_assessment
    )

    return {
        "context_available": context_available,
        "current_stage": current_stage,
        "service_camp": service_camp,
        "dossier_summary": {
            "training_clearance": dossier.training_clearance,
            "has_recorded_restrictions": bool(dossier.restrictions.strip()),
            "has_recorded_goal": bool(dossier.goal.strip()),
        } if dossier else None,
        "training_day": user.training_day,
        "latest_checkin": latest_checkin,
        "latest_training_log": latest_training_log,
        "latest_assessment": latest_assessment,
        "latest_coach_reply": latest_coach_reply,
        "stage_training_content": stage_training_content,
        "today_plan_available": False,
        "today_plan_summary": _TODAY_PLAN_UNAVAILABLE_SUMMARY,
        "missing_fields": missing_fields,
        "risk_text_for_rules": _build_risk_text_for_rules(
            latest_checkin=latest_checkin,
            latest_training_log=latest_training_log,
            latest_assessment=latest_assessment,
        ),
    }
