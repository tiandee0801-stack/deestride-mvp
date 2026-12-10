from __future__ import annotations

import json
import logging
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import and_, or_
from sqlmodel import Session, col, select

from backend.app.core.database import get_session
from backend.app.models.retrieval_log import RetrievalLog
from backend.app.models.knowledge import KnowledgeChunk
from backend.app.models.risk_ticket import RiskTicket
from backend.app.models.user import User
from backend.app.schemas.ask import AskHistoryItem, AskReference, AskRequest, AskResponse, AskSource, AskTrainingContext
from backend.app.schemas.risk_ticket import TicketSubmission
from backend.app.services.access import LearnerUser, learner_scope
from backend.app.services.chunk_retriever import ChunkRetrievalItem, retrieval_candidate_rows_stmt
from backend.app.services.delivery import authorize_delivery_task, delivery_task_is_active
from backend.app.services.educational_evidence import (
    NHS_PERSISTENT_ANKLE_URL,
    PUBLIC_EDUCATION_TYPE,
    PUBLIC_REFERENCE_URLS,
    detect_acute_ankle_risk,
    detect_recurrent_ankle_swelling,
    generate_educational_response,
    retrieve_educational_evidence,
)
from backend.app.services.hybrid_retrieval import SearchResult, retrieve_for_learner
from backend.app.services.faq_matcher import match_faq
from backend.app.services.learner_context import get_learner_context
from backend.app.services.llm_provider import (
    GENERAL_RAG_MIN_SCORE,
    INTENT_GENERAL_RAG,
    INTENT_TODAY_TRAINING_CHECK,
    classify_answer_intent,
    clean_chunk_text,
    generate_rag_answer,
    sanitize_assistant_answer_text,
    sanitize_rag_answer,
    select_chunks_for_intent,
)
from backend.app.services.query_route import (
    ROUTE_RISK_SYMPTOM,
    ROUTE_UNKNOWN,
    classify_ask_boundary,
    classify_query_route,
    should_apply_context_risk,
    should_intercept_risk,
)
from backend.app.services.risk_answer_builder import build_risk_warning_answer
from backend.app.services.risk_detector import (
    RiskDetectionResult,
    detect_reported_risk,
    detect_risk,
    should_create_ticket_for_query_risk,
)
from backend.app.services.risk_tickets import replied_ticket_ids, ticket_status

router = APIRouter(tags=["ask"])
logger = logging.getLogger(__name__)

_FAQ_THRESHOLD = 0.8
_PG_INT_MIN = -2_147_483_648
_PG_INT_MAX = 2_147_483_647

_FALLBACK_ANSWER = (
    "训练营知识库里暂时没有找到足够相关的依据来回答这个问题。"
    "你可以补充想了解的脚踝问题、相关动作或训练阶段，也可以主动联系教练确认。"
)
_MEDICAL_BOUNDARY_ANSWER = (
    "这涉及需要医疗专业人员确认的事项。请把症状、报告、用药问题或术后限制带给医生或原治疗团队。"
    "涉及承重或训练时，请按已有医嘱执行，并先确认是否获准开始或调整。"
)
_MEDICAL_ASSESSMENT_METHOD = "medical_assessment"
_RECURRENT_SWELLING_ANSWER = (
    "你说脚踝在活动后反复肿起来。建议安排一次线下医疗评估，查清反复肿胀的原因。\n"
    "就诊时可以告诉医生哪些活动会诱发肿胀、多久消退，以及是否伴随疼痛或影响走路。"
)
_RECURRENT_SWELLING_REFERENCE = AskReference(
    title="剑桥大学医院 NHS · 脚踝扭伤后注意事项",
    locator="What should I expect and what can I do to help my ankle to heal?",
    url=NHS_PERSISTENT_ANKLE_URL,
)
_COACH_REVIEW_ANSWER = (
    "是否适合开始、增加或恢复这项训练，需要教练结合你的现有活动许可、功能表现和训练反应复核。"
    "请主动联系教练，说明想恢复的动作、近期训练反应和已有的限制。如有医疗限制，以治疗团队的要求为准。"
)
_SCHEDULE_UNAVAILABLE_ANSWER = "当前系统没有找到明确的今日训练安排。请查看正式课表或主动向教练确认。"

_TICKET_NOT_REQUESTED = "risk_warning_without_ticket"
_TICKET_SUBMISSION_FAILED = "risk_warning_ticket_failed"


def _finalize_learner_visible_answer(answer: str) -> str:
    return sanitize_assistant_answer_text(answer or "")


def _resolve_user_id(session: Session, user_id: int | None) -> int | None:
    """Resolve a valid user id for optional logging/tickets; never block the ask flow."""
    if user_id is None or user_id == 0:
        return None
    if user_id < _PG_INT_MIN or user_id > _PG_INT_MAX:
        return None
    user = session.get(User, user_id)
    if user is None:
        return None
    return user_id


def _resolve_conversation_id(conversation_id: int | None) -> int | None:
    """Keep conversation_id within PostgreSQL INTEGER range (frontend may send Date.now())."""
    if conversation_id is None:
        return None
    if conversation_id < _PG_INT_MIN or conversation_id > _PG_INT_MAX:
        return None
    return conversation_id


def _persist_log(session: Session, **fields: object) -> RetrievalLog:
    row = RetrievalLog(**fields)  # type: ignore[arg-type]
    session.add(row)
    session.flush()
    session.refresh(row)
    return row


def _try_persist_ask_log(
    session: Session,
    *,
    query: str,
    answer: str,
    final_answer_type: str,
    retrieval_method: str,
    resolved_user_id: int | None,
    resolved_conversation_id: int | None,
    log_context: str,
    **extra_fields: object,
) -> int | None:
    try:
        log = _persist_log(
            session,
            user_id=resolved_user_id,
            conversation_id=resolved_conversation_id,
            query=query,
            final_answer_type=final_answer_type,
            retrieval_method=retrieval_method,
            answer=answer,
            **extra_fields,
        )
        session.commit()
        session.refresh(log)
        return log.id  # type: ignore[return-value]
    except Exception:
        session.rollback()
        logger.warning(
            "failed to persist ask retrieval log",
            extra={
                "log_context": log_context,
                "final_answer_type": final_answer_type,
                "retrieval_method": retrieval_method,
                "has_resolved_user_id": resolved_user_id is not None,
                "has_resolved_conversation_id": resolved_conversation_id is not None,
            },
        )
        return None


def _create_risk_ticket(
    session: Session,
    *,
    user_id: int,
    query: str,
    risk: RiskDetectionResult,
    log_id: int,
) -> RiskTicket:
    keywords = "、".join(risk.matched_keywords) if risk.matched_keywords else ""
    description = (
        f"用户提问：{query}\n"
        f"命中规则：{risk.rule_name}\n"
        f"风险等级：{risk.risk_level}\n"
        f"触发关键词：{keywords}"
    )
    title = f"问答风险：{risk.rule_name or '风险规则'}"
    row = RiskTicket(
        user_id=user_id,
        source_type="message",
        source_id=log_id,
        title=title,
        description=description,
        risk_level=risk.risk_level or "high",
        status="open",
    )
    session.add(row)
    session.flush()
    session.refresh(row)
    return row


def _risk_context_from_detection(risk: RiskDetectionResult) -> dict[str, object]:
    if not risk.matched:
        return {}
    return {
        "risk_level": risk.risk_level,
        "risk_rule_id": risk.rule_id,
    }


def _filter_chunks_by_min_score(
    chunks: list[ChunkRetrievalItem],
    min_score: float,
) -> list[ChunkRetrievalItem]:
    return [c for c in chunks if c.score + 1e-9 >= min_score]


def _ask_references(raw: str | None) -> list[AskReference]:
    """Expose only portable provenance from a readable knowledge chunk."""
    try:
        metadata = json.loads(raw or "{}")
    except ValueError:
        return []
    refs = metadata.get("sources") if isinstance(metadata, dict) else None
    if not isinstance(refs, list):
        return []
    result = []
    for item in refs[:12]:
        if not isinstance(item, dict):
            continue
        title, locator = item.get("title"), item.get("locator")
        if any(not isinstance(value, str) or not value.strip() for value in (title, locator)):
            continue
        start, end = item.get("pdf_page_start"), item.get("pdf_page_end")
        if type(start) is int and type(end) is int and 1 <= start <= end:
            result.append(AskReference(title=title, locator=locator, pdf_page_start=start, pdf_page_end=end))
            continue
        doi, url = item.get("doi"), item.get("url")
        if isinstance(url, str) and url in PUBLIC_REFERENCE_URLS and doi is None:
            result.append(AskReference(title=title, locator=locator, url=url))
            continue
        if not isinstance(doi, str) or not doi.startswith("10.") or not isinstance(url, str):
            continue
        try:
            link = urlsplit(url)
        except ValueError:
            continue
        if link.scheme == "https" and link.hostname and link.username is None and link.password is None:
            result.append(AskReference(title=title, locator=locator, doi=doi, url=url))
    return result


def _chunks_to_sources(chunks: list[ChunkRetrievalItem]) -> list[AskSource]:
    return [
        AskSource(
            doc_id=c.doc_id,
            chunk_id=c.chunk_id,
            title=c.title,
            section_title=c.section_title,
            score=c.score,
            references=_ask_references(c.metadata_json),
        )
        for c in chunks
    ]


def _respond_risk_warning(
    session: Session,
    *,
    query: str,
    resolved_user_id: int | None,
    resolved_conversation_id: int | None,
    risk: RiskDetectionResult,
    create_ticket: bool = True,
    from_context: bool = False,
    learner_context: dict[str, object] | None = None,
    answer_override: str | None = None,
) -> AskResponse:
    answer = answer_override or build_risk_warning_answer(
        query,
        risk,
        from_context=from_context,
        learner_context=learner_context,
    )
    log_id = None
    ticket_id: int | None = None
    submission: TicketSubmission = "failed" if create_ticket else "not_requested"
    if create_ticket and resolved_user_id is not None:
        try:
            log = _persist_log(
                session,
                user_id=resolved_user_id,
                conversation_id=resolved_conversation_id,
                query=query,
                answer=answer,
                final_answer_type="risk_warning",
                retrieval_method="risk_rule",
                risk_level=risk.risk_level,
                risk_rule_id=risk.rule_id,
            )
            assert log.id is not None
            ticket = _create_risk_ticket(
                session,
                user_id=resolved_user_id,
                query=query,
                risk=risk,
                log_id=log.id,
            )
            assert ticket.id is not None
            log.ticket_id = ticket.id
            session.add(log)
            log_id, ticket_id = log.id, ticket.id
            session.commit()
            submission = "created"
        except Exception:
            session.rollback()
            log_id = ticket_id = None
            logger.warning("failed to persist risk ticket and linked ask history")

    if log_id is None:
        # Keep the warning in history even if the ticket transaction rolls back.
        log_id = _try_persist_ask_log(
            session,
            query=query,
            answer=answer,
            final_answer_type="risk_warning",
            retrieval_method="risk_rule",
            resolved_user_id=resolved_user_id,
            resolved_conversation_id=resolved_conversation_id,
            log_context="risk_warning",
            risk_level=risk.risk_level,
            risk_rule_id=risk.rule_id,
            intent=_TICKET_SUBMISSION_FAILED if create_ticket else _TICKET_NOT_REQUESTED,
        )

    return AskResponse(
        answer=_finalize_learner_visible_answer(answer),
        final_answer_type="risk_warning",
        retrieval_method="risk_rule",
        risk_level=risk.risk_level,
        ticket_id=ticket_id,
        ticket_status="open" if ticket_id is not None else None,
        ticket_submission=submission,
        log_id=log_id,
    )


def _respond_fallback(
    session: Session,
    *,
    query: str,
    resolved_user_id: int | None,
    resolved_conversation_id: int | None,
    risk: RiskDetectionResult,
    top_score: float | None = None,
    intent: str = INTENT_GENERAL_RAG,
    retrieval_method: str = "insufficient_evidence",
    answer: str = _FALLBACK_ANSWER,
) -> AskResponse:
    answer = _finalize_learner_visible_answer(answer)
    risk_ctx = _risk_context_from_detection(risk)
    log_id = _try_persist_ask_log(
        session,
        query=query,
        answer=answer,
        final_answer_type="fallback",
        retrieval_method=retrieval_method,
        resolved_user_id=resolved_user_id,
        resolved_conversation_id=resolved_conversation_id,
        log_context="fallback",
        intent=intent,
        similarity_score=top_score,
        **risk_ctx,
    )

    return AskResponse(
        answer=answer,
        final_answer_type="fallback",
        retrieval_method=retrieval_method,
        risk_level=risk.risk_level if risk.matched else None,
        similarity_score=top_score,
        log_id=log_id,
    )


def _maybe_context_risk_warning(
    session: Session,
    *,
    query: str,
    route: str,
    learner_context: dict[str, object],
    resolved_user_id: int | None,
    resolved_conversation_id: int | None,
) -> AskResponse | None:
    if not should_apply_context_risk(route, query):
        return None
    context_risk_text = str(learner_context.get("risk_text_for_rules") or "").strip()
    if not context_risk_text:
        return None
    context_risk = detect_risk(context_risk_text, session)
    if not should_intercept_risk(context_risk):
        return None
    return _respond_risk_warning(
        session,
        query=query,
        resolved_user_id=resolved_user_id,
        resolved_conversation_id=resolved_conversation_id,
        risk=context_risk,
        create_ticket=False,
        from_context=True,
        learner_context=learner_context,
    )


def _process_faq_rag_llm(
    session: Session,
    *,
    query: str,
    resolved_user_id: int | None,
    resolved_conversation_id: int | None,
    learner_context: dict[str, object],
    risk: RiskDetectionResult,
    education: ChunkRetrievalItem | None = None,
) -> AskResponse:
    risk_ctx = _risk_context_from_detection(risk)

    faq = match_faq(query, session, threshold=_FAQ_THRESHOLD) if education is None else None
    faq_answer = sanitize_rag_answer(faq.answer or "") if faq is not None else ""
    if faq is not None and faq.matched and faq_answer:
        answer = faq_answer
        log_id = _try_persist_ask_log(
            session,
            query=query,
            answer=answer,
            final_answer_type="faq_direct",
            retrieval_method="qa",
            resolved_user_id=resolved_user_id,
            resolved_conversation_id=resolved_conversation_id,
            log_context="faq_direct",
            matched_qa_id=faq.faq_id,
            similarity_score=faq.score,
            **risk_ctx,
        )

        return AskResponse(
            answer=answer,
            final_answer_type="faq_direct",
            retrieval_method="qa",
            risk_level=risk.risk_level if risk.matched else None,
            matched_qa_id=faq.faq_id,
            similarity_score=faq.score,
            log_id=log_id,
        )

    retrieval = (
        SearchResult(
            [education],
            "evidence_card_local_qwen" if education.match_reason == "education_local_model"
            else "evidence_card_lexical",
        )
        if education is not None
        else retrieve_for_learner(session, query, learner_context)
    )
    intent = classify_answer_intent(query)
    # Questions about training content can contain “today” without requesting
    # permission. After the boundary check, treat them as educational queries.
    if intent == INTENT_TODAY_TRAINING_CHECK:
        intent = INTENT_GENERAL_RAG
    raw_top = retrieval.items[0].score if retrieval.items else None
    eligible = _filter_chunks_by_min_score(retrieval.items, GENERAL_RAG_MIN_SCORE)
    eligible = [
        item for item in eligible
        if (education is not None or item.doc_type != PUBLIC_EDUCATION_TYPE)
        and sanitize_rag_answer(clean_chunk_text(item.chunk_text))
    ]
    selected = select_chunks_for_intent(query, intent, eligible)
    if not selected:
        return _respond_fallback(
            session,
            query=query,
            resolved_user_id=resolved_user_id,
            resolved_conversation_id=resolved_conversation_id,
            risk=risk,
            top_score=raw_top,
            intent=intent,
        )

    fallback_answer = sanitize_rag_answer(clean_chunk_text(selected[0].chunk_text))
    answer = fallback_answer
    retrieval_method = retrieval.method
    if education is None:
        answer = generate_rag_answer(
            query,
            selected,
            fallback_answer,
            intent=intent,
            # Context can help retrieve sources. Course enrollment and prior
            # feedback do not establish current permission for a new activity.
            learner_context=None,
        ).answer
    else:
        synthesized = generate_educational_response(query, selected[0])
        if synthesized:
            learner_answer = sanitize_rag_answer(synthesized)
            if learner_answer and learner_answer != fallback_answer:
                answer = learner_answer
                retrieval_method = "education_local_qwen_grounded"
    chunk_ids = [c.chunk_id for c in selected]
    sources = _chunks_to_sources(selected)
    top_score = selected[0].score

    log_id = _try_persist_ask_log(
        session,
        query=query,
        answer=answer,
        final_answer_type="rag_answer",
        retrieval_method=retrieval_method,
        resolved_user_id=resolved_user_id,
        resolved_conversation_id=resolved_conversation_id,
        log_context="rag_answer",
        intent=intent,
        matched_chunk_ids=json.dumps(chunk_ids, ensure_ascii=False),
        rewritten_query=retrieval.rewritten_query,
        rerank_scores=json.dumps(retrieval.ranking_scores) if retrieval.ranking_scores else None,
        similarity_score=top_score,
        **risk_ctx,
    )

    return AskResponse(
        answer=_finalize_learner_visible_answer(answer),
        final_answer_type="rag_answer",
        retrieval_method=retrieval_method,
        risk_level=risk.risk_level if risk.matched else None,
        matched_chunk_ids=chunk_ids,
        similarity_score=top_score,
        sources=sources,
        log_id=log_id,
    )


def _process_ask(body: AskRequest, session: Session) -> AskResponse:
    query = (body.query or "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    resolved_user_id = _resolve_user_id(session, body.user_id)
    resolved_conversation_id = _resolve_conversation_id(body.conversation_id)

    acute_risk = detect_acute_ankle_risk(query)
    risk = detect_reported_risk(query, session)
    if acute_risk is not None and (acute_risk.risk_level == "emergency" or risk.risk_level != "emergency"):
        risk = acute_risk
    route = classify_query_route(query, session, reported_risk=risk)

    if route == ROUTE_RISK_SYMPTOM:
        return _respond_risk_warning(
            session,
            query=query,
            resolved_user_id=resolved_user_id,
            resolved_conversation_id=resolved_conversation_id,
            risk=risk,
            create_ticket=acute_risk is not None or should_create_ticket_for_query_risk(query, risk),
            answer_override=risk.response_template if risk is acute_risk else None,
        )

    if detect_recurrent_ankle_swelling(query):
        response = _respond_fallback(
            session,
            query=query,
            resolved_user_id=resolved_user_id,
            resolved_conversation_id=resolved_conversation_id,
            risk=risk,
            retrieval_method=_MEDICAL_ASSESSMENT_METHOD,
            answer=_RECURRENT_SWELLING_ANSWER,
        )
        response.guidance_references = [_RECURRENT_SWELLING_REFERENCE]
        return response

    boundary = classify_ask_boundary(query)
    learner_context = get_learner_context(session, resolved_user_id)
    if boundary != "posted_schedule":
        context_block = _maybe_context_risk_warning(
            session,
            query=query,
            route=route,
            learner_context=learner_context,
            resolved_user_id=resolved_user_id,
            resolved_conversation_id=resolved_conversation_id,
        )
        if context_block is not None:
            return context_block

    education = retrieve_educational_evidence(session, query) if boundary is None else None
    if boundary or (route == ROUTE_UNKNOWN and education is None):
        answer = {
            "medical_boundary": _MEDICAL_BOUNDARY_ANSWER,
            "coach_review": _COACH_REVIEW_ANSWER,
            "posted_schedule": _SCHEDULE_UNAVAILABLE_ANSWER,
        }.get(boundary or "", _FALLBACK_ANSWER)
        if boundary == "posted_schedule" and learner_context.get("today_plan_available") is True:
            answer = str(learner_context.get("today_plan_summary") or "").strip() or answer
        return _respond_fallback(
            session,
            query=query,
            resolved_user_id=resolved_user_id,
            resolved_conversation_id=resolved_conversation_id,
            risk=risk,
            retrieval_method=boundary or "insufficient_evidence",
            answer=answer,
        )

    return _process_faq_rag_llm(
        session,
        query=query,
        resolved_user_id=resolved_user_id,
        resolved_conversation_id=resolved_conversation_id,
        learner_context=learner_context,
        risk=risk,
        education=education,
    )


@router.get("/history", response_model=list[AskHistoryItem])
def ask_history(
    session: Annotated[Session, Depends(get_session)],
    user_id: int = Query(...),
    limit: int = Query(default=20, ge=1, le=100),
    actor: LearnerUser = None,
    conversation_id: Annotated[int | None, Query(ge=0, le=_PG_INT_MAX)] = None,
) -> list[AskHistoryItem]:
    user_id = learner_scope(actor, user_id)
    statement = select(RetrievalLog).where(
        RetrievalLog.user_id == user_id,
        or_(RetrievalLog.conversation_id.is_(None), RetrievalLog.conversation_id >= 0),
    )
    if conversation_id is not None:
        statement = statement.where(RetrievalLog.conversation_id == conversation_id)
    rows = session.exec(statement.order_by(col(RetrievalLog.created_at).desc(), col(RetrievalLog.id).desc()).limit(limit)).all()
    if not rows:
        return []
    linked_tickets = list(session.exec(select(RiskTicket).where(
        RiskTicket.user_id == user_id,
        or_(
            RiskTicket.id.in_([log.ticket_id for log in rows if log.ticket_id is not None]),
            and_(RiskTicket.source_type == "message", RiskTicket.source_id.in_([log.id for log in rows])),
        ),
    )).all())
    replies = replied_ticket_ids(session, linked_tickets)
    by_ticket_id = {ticket.id: ticket for ticket in linked_tickets}
    by_log_id = {ticket.source_id: ticket for ticket in linked_tickets if ticket.source_type == "message"}
    source_ids = {log.id: _recorded_source_ids(log) for log in rows}
    all_source_ids = {source_id for ids in source_ids.values() for source_id in ids}
    readable_sources = {}
    if all_source_ids:
        for chunk, document in session.exec(retrieval_candidate_rows_stmt().where(KnowledgeChunk.id.in_(all_source_ids))):
            readable_sources[chunk.id] = (chunk, document)
    return [
        _ask_history_item(
            log, by_ticket_id.get(log.ticket_id) or by_log_id.get(log.id), replies,
            [
                AskSource(
                    doc_id=document.id, chunk_id=chunk.id, title=document.title,
                    section_title=chunk.section_title, score=log.similarity_score or 0.0,
                    references=_ask_references(chunk.metadata_json),
                )
                for chunk, document in (readable_sources[key] for key in source_ids[log.id] if key in readable_sources)
            ],
        )
        for log in rows
    ]


def _recorded_source_ids(log: RetrievalLog) -> list[int]:
    try:
        ids = json.loads(log.matched_chunk_ids or "[]")
    except ValueError:
        return []
    return [item for item in ids if type(item) is int][:12] if isinstance(ids, list) else []


def _ask_history_item(
    log: RetrievalLog, ticket: RiskTicket | None, replies: set[int], sources: list[AskSource]
) -> AskHistoryItem:
    submission: TicketSubmission | None = None
    if ticket is not None:
        submission = "created"
    elif log.intent == _TICKET_SUBMISSION_FAILED:
        submission = "failed"
    elif log.intent == _TICKET_NOT_REQUESTED:
        submission = "not_requested"
    elif log.final_answer_type == "risk_warning":
        submission = "not_recorded"
    return AskHistoryItem(
        id=log.id,  # type: ignore[arg-type]
        query=log.query or "",
        answer=log.answer or "",
        final_answer_type=log.final_answer_type,
        retrieval_method=log.retrieval_method,
        risk_level=log.risk_level,
        ticket_id=ticket.id if ticket is not None else None,
        ticket_status=ticket_status(ticket, has_reply=ticket.id in replies) if ticket is not None else None,
        ticket_submission=submission,
        sources=sources,
        guidance_references=(
            [_RECURRENT_SWELLING_REFERENCE] if log.retrieval_method == _MEDICAL_ASSESSMENT_METHOD else []
        ),
        created_at=log.created_at,
    )


def _visible_training_context(session: Session, actor: LearnerUser, task_id: int) -> AskTrainingContext:
    assert actor.id is not None
    task = authorize_delivery_task(session, learner_id=actor.id, task_id=task_id)
    if not delivery_task_is_active(session, task):
        raise HTTPException(status_code=409, detail="当前训练许可或训练营权限不足")
    return AskTrainingContext(id=task_id, title=task.title)


@router.get("/training-context/{task_id}", response_model=AskTrainingContext)
def ask_training_context(
    task_id: Annotated[int, Path(gt=0, le=_PG_INT_MAX)],
    session: Annotated[Session, Depends(get_session)],
    actor: LearnerUser,
) -> AskTrainingContext:
    return _visible_training_context(session, actor, task_id)


@router.post("", response_model=AskResponse)
@router.post("/", response_model=AskResponse)
def ask_question(
    body: AskRequest,
    session: Annotated[Session, Depends(get_session)],
    actor: LearnerUser = None,
) -> AskResponse:
    if actor is not None:
        body = body.model_copy(update={"user_id": learner_scope(actor, body.user_id)})
    if body.training_task_id is not None:
        if actor is None:
            raise HTTPException(status_code=401, detail="authentication required")
        _visible_training_context(session, actor, body.training_task_id)
    return _process_ask(body, session)
