"""MVP risk detection and ticket creation for training logs (not AI ask rules)."""

from __future__ import annotations

from typing import Optional

from sqlmodel import Session, select

from backend.app.models.risk_ticket import RiskTicket
from backend.app.models.training_log import TrainingLog

_HIGH_RISK_KEYWORDS: tuple[str, ...] = (
    "疼痛加重",
    "疼痛明显加重",
    "明显疼痛",
    "肿胀加重",
    "无法负重",
    "不敢落地",
    "不能走路",
    "麻木",
    "刺痛",
    "发热",
    "红肿",
)


def assess_training_log_risk(
    *,
    content: Optional[str],
    pain_before: Optional[int],
    pain_after: Optional[int],
    swelling_change: Optional[str],
    instability_status: Optional[str],
) -> tuple[bool, str, str]:
    """Return (should_create_ticket, risk_level, reason_label)."""
    reasons: list[str] = []
    pain = pain_after if pain_after is not None else pain_before
    if pain is not None and pain >= 7:
        reasons.append(f"疼痛评分 {pain}")

    swelling = (swelling_change or "").strip().lower()
    if swelling == "increased":
        reasons.append("肿胀加重")

    instability = (instability_status or "").strip().lower()
    if instability == "obvious":
        reasons.append("明显不稳")

    text = content or ""
    for keyword in _HIGH_RISK_KEYWORDS:
        if keyword in text:
            reasons.append(keyword)

    if not reasons:
        return False, "low", ""

    risk_level = "high"
    label = "、".join(dict.fromkeys(reasons))
    return True, risk_level, label


def maybe_create_training_log_ticket(session: Session, log: TrainingLog) -> Optional[RiskTicket]:
    should_create, risk_level, label = assess_training_log_risk(
        content=log.content,
        pain_before=log.pain_before,
        pain_after=log.pain_after,
        swelling_change=log.swelling_change,
        instability_status=log.instability_status,
    )
    if not should_create or log.id is None:
        return None

    existing = session.exec(
        select(RiskTicket).where(
            RiskTicket.source_type == "training_log",
            RiskTicket.source_id == log.id,
        )
    ).first()
    if existing is not None:
        return existing

    pain = log.pain_after if log.pain_after is not None else log.pain_before
    description_lines = [
        f"训练日志：{log.title or '未命名'}",
        f"疼痛评分：{pain if pain is not None else '—'}",
        f"肿胀变化：{log.swelling_change or 'none'}",
        f"不稳感：{log.instability_status or 'none'}",
        f"命中原因：{label}",
        f"反馈内容：{log.content or '—'}",
    ]
    ticket = RiskTicket(
        user_id=log.user_id,
        source_type="training_log",
        source_id=log.id,
        title=f"训练日志风险：{label}",
        description="\n".join(description_lines),
        risk_level=risk_level,
        status="open",
    )
    session.add(ticket)
    session.commit()
    session.refresh(ticket)
    return ticket
