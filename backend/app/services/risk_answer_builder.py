"""Build and sanitize learner-facing risk_warning answers."""

from __future__ import annotations

import re
from typing import Any

from backend.app.services.llm_provider import sanitize_assistant_answer_text
from backend.app.services.query_route import _is_current_training_check_query
from backend.app.services.risk_detector import RiskDetectionResult

_DISCLAIMER = "以上建议仅供参考，不构成医学诊断。"

_FORBIDDEN_RISK_PHRASES: tuple[str, ...] = (
    "反馈给教练",
    "反馈教练",
    "已提交",
    "已通知",
    "已转交",
)

_RISK_PHRASE_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("反馈给教练", "主动联系教练"),
    ("反馈教练", "主动联系教练"),
    ("并将情况反馈教练", "并主动联系教练"),
    ("记录疼痛与肿胀变化，并反馈教练", "记录疼痛与肿胀变化，并主动联系教练"),
    ("记录变化并尽快联系教练", "记录变化并尽快主动联系教练"),
    ("并尽快联系教练说明", "并尽快主动联系教练说明"),
    ("并尽快联系教练；", "并尽快主动联系教练；"),
    ("并尽快联系教练调整", "并尽快主动联系教练调整"),
    ("并尽快联系教练同步", "并尽快主动联系教练同步"),
    ("尽快联系教练", "主动联系教练"),
    ("联系教练说明", "主动联系教练说明"),
    ("联系教练调整", "主动联系教练调整"),
    ("联系教练同步", "主动联系教练同步"),
    ("联系教练以便", "主动联系教练以便"),
    ("联系教练或", "主动联系教练或"),
    ("联系教练获取", "主动联系教练获取"),
    ("联系教练确认", "主动联系教练确认"),
)


def _is_swelling_diet_risk_query(query: str) -> bool:
    q = query.strip()
    if not q:
        return False
    swelling_tokens = ("肿", "肿胀")
    diet_tokens = ("吃", "消肿", "饮食", "营养", "食物", "喝")
    return any(token in q for token in swelling_tokens) and any(
        token in q for token in diet_tokens
    )


def sanitize_risk_answer_wording(text: str) -> str:
    """Remove misleading ticket/submission wording from risk answers."""
    result = text.strip()
    for old, new in _RISK_PHRASE_REPLACEMENTS:
        result = result.replace(old, new)
    for phrase in _FORBIDDEN_RISK_PHRASES:
        if phrase in result:
            result = result.replace(phrase, "主动联系教练")
    result = re.sub(r"主动联系主动+", "主动联系", result)
    return result.strip()


def _build_context_training_risk_answer() -> str:
    return (
        "根据你最近的记录，肿胀有加重趋势，所以今天不建议做高强度训练或长时间负重训练。\n\n"
        "你可以先做三件事：\n\n"
        "1. 把训练强度降下来，以轻量活动度、温和活动范围训练或教练已安排的基础动作为主；\n"
        "2. 观察训练前后疼痛和肿胀变化，如果训练后明显加重，就先停止当天训练；\n"
        "3. 适当抬高、休息，必要时冰敷。\n\n"
        "如果肿胀持续加重，或同时出现明显疼痛、发热、无法负重等情况，"
        "请主动联系教练或及时就医。"
        f"\n\n{_DISCLAIMER}"
    )


def _build_swelling_diet_risk_answer() -> str:
    return (
        "你这个问题里已经提到肿胀明显加重，所以先不要把重点只放在「吃什么消肿」上。\n\n"
        "饮食上可以保持清淡、保证优质蛋白和蔬果摄入、少吃高盐食物；"
        "但饮食不能替代对肿胀变化原因的判断。\n\n"
        "更重要的是先减少高强度训练和长时间负重，观察肿胀变化。"
        "若肿胀继续加重，或伴随明显疼痛、发热、无法负重，请主动联系教练或及时就医。"
        f"\n\n{_DISCLAIMER}"
    )


def _ensure_disclaimer(text: str) -> str:
    if _DISCLAIMER not in text:
        return f"{text}\n\n{_DISCLAIMER}"
    return text


def build_risk_warning_answer(
    query: str,
    risk: RiskDetectionResult,
    *,
    from_context: bool = False,
    learner_context: dict[str, Any] | None = None,
) -> str:
    """Compose a risk_warning answer with route-specific enrichment and safe wording."""
    _ = learner_context  # reserved for future context-aware copy

    if from_context and _is_current_training_check_query(query):
        return sanitize_assistant_answer_text(_build_context_training_risk_answer())

    if _is_swelling_diet_risk_query(query):
        return sanitize_assistant_answer_text(_build_swelling_diet_risk_answer())

    base = risk.response_template or (
        "检测到需要关注的风险信号，请暂停训练并主动联系教练或就医。"
    )
    return sanitize_assistant_answer_text(
        _ensure_disclaimer(sanitize_risk_answer_wording(base))
    )
