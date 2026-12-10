"""MVP risk rule matching for ankle training camp Q&A."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from sqlmodel import Session, col, select

from backend.app.models.risk_rule import RiskRule

_RISK_LEVEL_RANK: dict[str, int] = {
    "emergency": 4,
    "high": 3,
    "medium": 2,
    "low": 1,
}

# 口语化补充：关键词子串未命中时的 pattern 兜底（仍映射到 DB 中的 risk_rules）
_COLLOQUIAL_RULE_PATTERNS: list[tuple[re.Pattern[str], str, str]] = [
    (
        re.compile(r"疼痛.{0,4}(加重|增加|加剧)|越来越疼|更疼了|疼痛加剧"),
        "明显疼痛加重",
        "pattern:pain_worsening",
    ),
    (
        re.compile(
            r"肿了|越来越肿|更肿了|肿得厉害|肿胀明显|训练后更肿|训练后肿了|肿胀.{0,4}加重"
        ),
        "肿胀加重",
        "pattern:swelling_worsening",
    ),
]


@dataclass
class RiskDetectionResult:
    matched: bool
    risk_level: str | None = None
    action: str | None = None
    rule_id: int | None = None
    rule_name: str | None = None
    matched_keywords: list[str] = field(default_factory=list)
    response_template: str | None = None


def _risk_level_rank(level: str) -> int:
    return _RISK_LEVEL_RANK.get(level.lower(), 0)


def _parse_keywords(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(parsed, list):
        return []
    return [str(k).strip() for k in parsed if str(k).strip()]


def _find_matched_keywords(query: str, keywords: list[str]) -> list[str]:
    normalized = query.strip().lower()
    if not normalized:
        return []
    return [kw for kw in keywords if kw.lower() in normalized]


def _find_colloquial_pattern_hits(
    query: str,
    rules_by_name: dict[str, RiskRule],
) -> list[tuple[RiskRule, list[str]]]:
    """Return (rule, pseudo_keywords) for colloquial regex matches."""
    hits: list[tuple[RiskRule, list[str]]] = []
    for pattern, rule_name, label in _COLLOQUIAL_RULE_PATTERNS:
        if not pattern.search(query):
            continue
        rule = rules_by_name.get(rule_name)
        if rule is None:
            continue
        hits.append((rule, [label]))
    return hits


def _result_from_rule(rule: RiskRule, matched_keywords: list[str]) -> RiskDetectionResult:
    return RiskDetectionResult(
        matched=True,
        risk_level=rule.risk_level,
        action=rule.action,
        rule_id=rule.id,
        rule_name=rule.name,
        matched_keywords=matched_keywords,
        response_template=rule.response_template,
    )


def _pick_best_match(
    candidates: list[tuple[RiskRule, list[str]]],
) -> RiskDetectionResult | None:
    best_rule: RiskRule | None = None
    best_keywords: list[str] = []
    best_rank = -1
    best_priority = -1

    for rule, keywords in candidates:
        rank = _risk_level_rank(rule.risk_level)
        priority = rule.priority
        if rank > best_rank or (rank == best_rank and priority > best_priority):
            best_rank = rank
            best_priority = priority
            best_rule = rule
            best_keywords = keywords

    if best_rule is None:
        return None
    return _result_from_rule(best_rule, best_keywords)


_STRONG_RISK_QUERY_SIGNALS: tuple[str, ...] = (
    "不敢落地",
    "无法负重",
    "不能负重",
    "不能走路",
    "不能行走",
    "走不了路",
    "红肿发热",
    "发热",
    "麻木",
    "休息也疼",
    "晚上痛醒",
    "疼痛明显加重",
    "越来越疼",
    "剧痛",
    "变形",
    "怀疑骨折",
    "踩不住",
    "站不住",
    "无法站立",
)


_RISK_SENTENCE_BREAK = re.compile(r"[。！？!?；;\n]+")
_RISK_CLAUSE_BREAK = re.compile(r"[，,]+|但是|不过|然而|但")
_RISK_EDUCATIONAL_CLAUSE = re.compile(
    r"^(?:请问|我想了解|我想知道|想了解|问个科普)?\s*"
    r"(?:科普|什么是|什么叫|假设|假如|如果|举例|如何判断|怎样判断|"
    r"(?:为什么|为啥|为何)(?:要|需要)?(?:看|测|评估|观察|检查)"
    r"(?!.*(?:我(?:的)?(?:脚踝|脚|腿|现在|今天|最近)|本人|现在突然)))"
)
_RISK_EXPLICIT_NEGATION = re.compile(
    r"^(?:我(?:的)?|本人|现在|今天|目前|脚踝|脚|感觉|还有|也|都|已经|仍|并|暂时|\s)*"
    r"(?:没有|并未|未出现|没出现|没感觉到|没有出现|不再(?!能|敢))"
)
_RISK_SELF_REPORT = re.compile(r"我|本人|现在|刚刚|今天")
_RISK_EXPLICIT_SELF_REPORT = re.compile(r"我(?:自己|本人)?(?:的)?(?:现在|刚刚|刚才|今天)|^本人")
_RISK_DEFINITION = re.compile(r"是什么意思|是什么症状|有什么表现|代表什么|指什么")


def _reported_clauses(query: str) -> str:
    clauses = []
    for sentence in _RISK_SENTENCE_BREAK.split(query.strip()):
        educational = bool(_RISK_EDUCATIONAL_CLAUSE.search(sentence.strip()))
        for part in _RISK_CLAUSE_BREAK.split(sentence):
            text = part.strip()
            if not text or _RISK_EDUCATIONAL_CLAUSE.search(text) or _RISK_EXPLICIT_NEGATION.search(text):
                continue
            if educational and not _RISK_EXPLICIT_SELF_REPORT.search(text):
                continue
            if _RISK_DEFINITION.search(text) and not _RISK_SELF_REPORT.search(text):
                continue
            clauses.append(text)
    return "，".join(clauses)


def detect_reported_risk(query: str, session: Session) -> RiskDetectionResult:
    """Apply rules to reported signals without opening a case for a definition or hypothetical."""
    text = _reported_clauses(query)
    return detect_risk(text, session) if text else RiskDetectionResult(matched=False)


def query_has_strong_risk_signal(query: str) -> bool:
    """True when the query itself expresses signals that warrant a coach ticket."""
    q = _reported_clauses(query)
    if not q:
        return False
    return any(signal in q for signal in _STRONG_RISK_QUERY_SIGNALS)


def should_create_ticket_for_query_risk(query: str, risk: RiskDetectionResult) -> bool:
    """Only auto-create tickets when the query expresses strong risk signals."""
    if not risk.matched:
        return False
    return query_has_strong_risk_signal(query)


def detect_risk(query: str, session: Session) -> RiskDetectionResult:
    """Match user query against enabled risk_rules (keyword substring, no LLM)."""
    rules = list(
        session.exec(
            select(RiskRule)
            .where(RiskRule.enabled == True)  # noqa: E712
            .order_by(col(RiskRule.priority).desc(), col(RiskRule.id).asc())
        ).all()
    )

    rules_by_name = {rule.name: rule for rule in rules}
    candidates: list[tuple[RiskRule, list[str]]] = []

    for rule in rules:
        keywords = _parse_keywords(rule.trigger_keywords)
        hits = _find_matched_keywords(query, keywords)
        if hits:
            candidates.append((rule, hits))

    if not candidates:
        candidates.extend(_find_colloquial_pattern_hits(query, rules_by_name))

    best = _pick_best_match(candidates)
    if best is None:
        return RiskDetectionResult(matched=False)
    return best
