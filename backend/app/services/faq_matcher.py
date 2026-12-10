"""MVP FAQ direct-answer matching (lexical placeholder, no embedding)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from sqlmodel import Session, col, select

from backend.app.models.knowledge import FAQ

_TAG_BOOST = 0.08
_TAG_BOOST_CAP = 0.24
_CATEGORY_BOOST = 0.02


@dataclass
class FAQMatchResult:
    matched: bool
    faq_id: int | None = None
    question: str | None = None
    answer: str | None = None
    category: str | None = None
    tags: list[str] = field(default_factory=list)
    score: float = 0.0
    threshold: float = 0.8


def _parse_tags(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return []
    if not isinstance(parsed, list):
        return []
    return [str(t).strip() for t in parsed if str(t).strip()]


def _lexical_ratio(query: str, text: str) -> float:
    q = query.strip().lower()
    t = text.strip().lower()
    if not q or not t:
        return 0.0
    return SequenceMatcher(None, q, t).ratio()


def _tag_boost(query: str, tags: list[str]) -> float:
    normalized = query.strip().lower()
    if not normalized or not tags:
        return 0.0
    hits = sum(1 for tag in tags if tag.lower() in normalized)
    if hits == 0:
        return 0.0
    return min(_TAG_BOOST_CAP, hits * _TAG_BOOST)


def _category_boost(query: str, category: str | None) -> float:
    if not category:
        return 0.0
    cat = category.strip().lower().replace("_", " ")
    if not cat:
        return 0.0
    normalized = query.strip().lower()
    if cat in normalized or normalized in cat:
        return _CATEGORY_BOOST
    return 0.0


def _score_faq(query: str, faq: FAQ) -> float:
    base = _lexical_ratio(query, faq.question)
    tags = _parse_tags(faq.tags)
    boosted = base + _tag_boost(query, tags) + _category_boost(query, faq.category)
    return min(1.0, boosted)


def match_faq(query: str, session: Session, threshold: float = 0.8) -> FAQMatchResult:
    """Match query to best enabled FAQ by lexical similarity (placeholder for embedding)."""
    faqs = list(
        session.exec(
            select(FAQ)
            .where(FAQ.enabled == True)  # noqa: E712
            .order_by(col(FAQ.priority).desc(), col(FAQ.id).asc())
        ).all()
    )

    best_faq: FAQ | None = None
    best_score = 0.0

    for faq in faqs:
        score = _score_faq(query, faq)
        if score > best_score:
            best_score = score
            best_faq = faq
        elif score == best_score and best_faq is not None and faq.priority > best_faq.priority:
            best_faq = faq

    if best_faq is None or best_score + 1e-9 < threshold:
        return FAQMatchResult(matched=False, score=best_score, threshold=threshold)

    return FAQMatchResult(
        matched=True,
        faq_id=best_faq.id,
        question=best_faq.question,
        answer=best_faq.answer,
        category=best_faq.category,
        tags=_parse_tags(best_faq.tags),
        score=best_score,
        threshold=threshold,
    )
