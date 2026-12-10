from __future__ import annotations

import json
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlmodel import Session, col, select

from backend.app.core.database import get_session
from backend.app.models.knowledge import FAQ, KnowledgeChunk, KnowledgeDocument
from backend.app.models.retrieval_log import RetrievalLog
from backend.app.models.risk_rule import RiskRule
from backend.app.models.risk_ticket import RiskTicket
from backend.app.models.user import User
from backend.app.schemas.retrieval_log import (
    FaqSourceSummary,
    KnowledgeSourceSummary,
    RetrievalLogListItem,
    RiskRuleSourceSummary,
    SourceSummary,
    UnknownSourceSummary,
)

from backend.app.services.access import CoachUser
from backend.app.services.camp_access import (
    assigned_learner_ids, require_coach_learner_access, require_service_coach_access,
    service_coach_learner_ids,
)

router = APIRouter(tags=["admin-retrieval-logs"])

_DEFAULT_LIMIT = 20
_MAX_LIMIT = 100
_LIST_SUMMARY_MAX = 160
_DETAIL_SUMMARY_MAX = 2000


def _eval_safe_filter():
    return or_(
        RetrievalLog.conversation_id.is_(None),
        RetrievalLog.conversation_id >= 0,
    )


def _risk_work_order_log():
    legacy_ticket = select(RiskTicket.id).where(
        RiskTicket.user_id == RetrievalLog.user_id,
        RiskTicket.source_type == "message",
        RiskTicket.source_id == RetrievalLog.id,
    ).exists()
    return or_(
        RetrievalLog.ticket_id.is_not(None),
        func.coalesce(RetrievalLog.final_answer_type, "") == "risk_warning",
        legacy_ticket,
    )


def _truncate_summary(text: Optional[str], max_len: int) -> str:
    raw = (text or "").strip()
    if not raw:
        return ""
    if len(raw) <= max_len:
        return raw
    return raw[: max_len - 1].rstrip() + "…"


def _parse_chunk_ids(raw: Optional[str]) -> list[int]:
    if not raw or not str(raw).strip():
        return []
    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return []
    if not isinstance(parsed, list):
        return []
    out: list[int] = []
    for item in parsed:
        if isinstance(item, int):
            out.append(item)
        elif isinstance(item, str) and item.isdigit():
            out.append(int(item))
    return out


def _load_users(session: Session, user_ids: set[int]) -> dict[int, User]:
    if not user_ids:
        return {}
    rows = session.exec(select(User).where(col(User.id).in_(user_ids))).all()
    return {row.id: row for row in rows if row.id is not None}


def _load_tickets(session: Session, ticket_ids: set[int]) -> dict[int, RiskTicket]:
    if not ticket_ids:
        return {}
    rows = session.exec(
        select(RiskTicket).where(col(RiskTicket.id).in_(ticket_ids))
    ).all()
    return {row.id: row for row in rows if row.id is not None}


def _load_faqs(session: Session, faq_ids: set[int]) -> dict[int, FAQ]:
    if not faq_ids:
        return {}
    rows = session.exec(select(FAQ).where(col(FAQ.id).in_(faq_ids))).all()
    return {row.id: row for row in rows if row.id is not None}


def _load_risk_rules(session: Session, rule_ids: set[int]) -> dict[int, RiskRule]:
    if not rule_ids:
        return {}
    rows = session.exec(select(RiskRule).where(col(RiskRule.id).in_(rule_ids))).all()
    return {row.id: row for row in rows if row.id is not None}


def _load_chunks_with_docs(
    session: Session, chunk_ids: set[int]
) -> dict[int, tuple[KnowledgeChunk, Optional[KnowledgeDocument]]]:
    if not chunk_ids:
        return {}
    chunks = session.exec(
        select(KnowledgeChunk).where(col(KnowledgeChunk.id).in_(chunk_ids))
    ).all()
    doc_ids = {c.doc_id for c in chunks if c.doc_id}
    docs: dict[int, KnowledgeDocument] = {}
    if doc_ids:
        doc_rows = session.exec(
            select(KnowledgeDocument).where(col(KnowledgeDocument.id).in_(doc_ids))
        ).all()
        docs = {row.id: row for row in doc_rows if row.id is not None}
    out: dict[int, tuple[KnowledgeChunk, Optional[KnowledgeDocument]]] = {}
    for chunk in chunks:
        if chunk.id is None:
            continue
        out[chunk.id] = (chunk, docs.get(chunk.doc_id))
    return out


def _build_source_summaries(
    log: RetrievalLog,
    *,
    faqs: dict[int, FAQ],
    chunks: dict[int, tuple[KnowledgeChunk, Optional[KnowledgeDocument]]],
    risk_rules: dict[int, RiskRule],
) -> list[SourceSummary]:
    summaries: list[SourceSummary] = []

    if log.matched_qa_id is not None:
        faq = faqs.get(log.matched_qa_id)
        if faq and faq.question:
            summaries.append(FaqSourceSummary(title=faq.question))
        else:
            summaries.append(UnknownSourceSummary(title="常见问题"))

    if log.risk_rule_id is not None:
        rule = risk_rules.get(log.risk_rule_id)
        if rule and rule.name:
            summaries.append(RiskRuleSourceSummary(title=rule.name))
        else:
            summaries.append(UnknownSourceSummary(title="风险规则"))

    for chunk_id in _parse_chunk_ids(log.matched_chunk_ids):
        pair = chunks.get(chunk_id)
        if pair is None:
            continue
        chunk, doc = pair
        title = (doc.title if doc and doc.title else None) or (
            chunk.section_title or "知识库文档"
        )
        section = chunk.section_title if chunk.section_title else None
        summaries.append(
            KnowledgeSourceSummary(title=title, section=section)
        )

    return summaries


def _build_list_item(
    log: RetrievalLog,
    *,
    users: dict[int, User],
    tickets: dict[int, RiskTicket],
    faqs: dict[int, FAQ],
    chunks: dict[int, tuple[KnowledgeChunk, Optional[KnowledgeDocument]]],
    risk_rules: dict[int, RiskRule],
    summary_max: int,
) -> RetrievalLogListItem:
    user = users.get(log.user_id) if log.user_id is not None else None
    ticket = tickets.get(log.ticket_id) if log.ticket_id is not None else None
    if ticket is not None and ticket.user_id != log.user_id:
        ticket = None

    return RetrievalLogListItem(
        id=log.id,  # type: ignore[arg-type]
        user_id=log.user_id,
        user_nickname=user.nickname if user else None,
        query=log.query or "",
        answer_summary=_truncate_summary(log.answer, summary_max),
        final_answer_type=log.final_answer_type,
        retrieval_method=log.retrieval_method,
        intent=log.intent,
        risk_level=log.risk_level,
        similarity_score=log.similarity_score,
        created_at=log.created_at,
        has_ticket=ticket is not None,
        ticket_status=ticket.status if ticket else None,
        source_summaries=_build_source_summaries(
            log, faqs=faqs, chunks=chunks, risk_rules=risk_rules
        ),
    )


def _collect_lookup_ids(
    logs: list[RetrievalLog],
) -> tuple[set[int], set[int], set[int], set[int], set[int]]:
    user_ids: set[int] = set()
    ticket_ids: set[int] = set()
    faq_ids: set[int] = set()
    chunk_ids: set[int] = set()
    rule_ids: set[int] = set()

    for log in logs:
        if log.user_id is not None:
            user_ids.add(log.user_id)
        if log.ticket_id is not None:
            ticket_ids.add(log.ticket_id)
        if log.matched_qa_id is not None:
            faq_ids.add(log.matched_qa_id)
        if log.risk_rule_id is not None:
            rule_ids.add(log.risk_rule_id)
        chunk_ids.update(_parse_chunk_ids(log.matched_chunk_ids))

    return user_ids, ticket_ids, faq_ids, chunk_ids, rule_ids


def _enrich_logs(
    session: Session,
    logs: list[RetrievalLog],
    *,
    summary_max: int,
) -> list[RetrievalLogListItem]:
    if not logs:
        return []

    user_ids, ticket_ids, faq_ids, chunk_ids, rule_ids = _collect_lookup_ids(logs)
    users = _load_users(session, user_ids)
    tickets = _load_tickets(session, ticket_ids)
    faqs = _load_faqs(session, faq_ids)
    chunks = _load_chunks_with_docs(session, chunk_ids)
    risk_rules = _load_risk_rules(session, rule_ids)

    return [
        _build_list_item(
            log,
            users=users,
            tickets=tickets,
            faqs=faqs,
            chunks=chunks,
            risk_rules=risk_rules,
            summary_max=summary_max,
        )
        for log in logs
    ]


@router.get("/", response_model=list[RetrievalLogListItem])
def list_retrieval_logs(
    session: Annotated[Session, Depends(get_session)],
    user_id: Optional[int] = Query(default=None),
    final_answer_type: Optional[str] = Query(default=None),
    retrieval_method: Optional[str] = Query(default=None),
    risk_level: Optional[str] = Query(default=None),
    intent: Optional[str] = Query(default=None),
    limit: int = Query(default=_DEFAULT_LIMIT, ge=1, le=_MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    actor: CoachUser = None,
) -> list[RetrievalLogListItem]:
    stmt = select(RetrievalLog).where(_eval_safe_filter())
    if actor is not None:
        stmt = stmt.where(RetrievalLog.user_id.in_(assigned_learner_ids(session, actor)))
        stmt = stmt.where(or_(
            ~_risk_work_order_log(), RetrievalLog.user_id.in_(service_coach_learner_ids(session, actor))
        ))
    if user_id is not None:
        stmt = stmt.where(RetrievalLog.user_id == user_id)
    if final_answer_type is not None:
        stmt = stmt.where(RetrievalLog.final_answer_type == final_answer_type)
    if retrieval_method is not None:
        stmt = stmt.where(RetrievalLog.retrieval_method == retrieval_method)
    if risk_level is not None:
        stmt = stmt.where(RetrievalLog.risk_level == risk_level)
    if intent is not None:
        stmt = stmt.where(RetrievalLog.intent == intent)
    stmt = (
        stmt.order_by(RetrievalLog.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    logs = list(session.exec(stmt).all())
    return _enrich_logs(session, logs, summary_max=_LIST_SUMMARY_MAX)


@router.get("/{log_id}", response_model=RetrievalLogListItem)
def get_retrieval_log(
    log_id: int,
    session: Annotated[Session, Depends(get_session)],
    actor: CoachUser = None,
) -> RetrievalLogListItem:
    log = session.get(RetrievalLog, log_id)
    if log is None:
        raise HTTPException(status_code=404, detail="retrieval log not found")
    if log.conversation_id is not None and log.conversation_id < 0:
        raise HTTPException(status_code=404, detail="retrieval log not found")
    if actor is not None:
        if log.user_id is None:
            raise HTTPException(status_code=404, detail="retrieval log not found")
        is_work_order = session.exec(
            select(RetrievalLog.id).where(RetrievalLog.id == log_id, _risk_work_order_log())
        ).first() is not None
        if is_work_order:
            require_service_coach_access(session, actor, log.user_id)
        else:
            require_coach_learner_access(session, actor, log.user_id)
    items = _enrich_logs(session, [log], summary_max=_DETAIL_SUMMARY_MAX)
    return items[0]
