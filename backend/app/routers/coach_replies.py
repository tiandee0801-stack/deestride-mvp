from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, col, select

from backend.app.core.database import get_session
from backend.app.models.coach_reply import CoachReply
from backend.app.models.retrieval_log import RetrievalLog
from backend.app.models.risk_ticket import RiskTicket
from backend.app.schemas.coach_reply import CoachReplyRead
from backend.app.schemas.risk_ticket import (
    CoachReviewReceipt, CoachReviewRequest, LearnerTicketDetail, LearnerTicketSummary,
)

from backend.app.services.access import LearnerUser, learner_scope
from backend.app.services.camp_access import learner_account_id
from backend.app.services.risk_tickets import (
    COACH_REVIEW_METHOD, COACH_REVIEW_TITLE, get_own_ticket, read_ticket_replies,
    replied_ticket_ids, request_coach_review, ticket_status,
)

router = APIRouter(tags=["coach-replies"])


@router.get("/", response_model=list[CoachReplyRead])
def list_coach_replies_for_user(
    session: Annotated[Session, Depends(get_session)],
    user_id: int | None = Query(default=None),
    related_type: Optional[str] = Query(default=None),
    related_id: Optional[int] = Query(default=None),
    actor: LearnerUser = None,
) -> list[CoachReply]:
    user_id = learner_scope(actor, user_id)
    stmt = select(CoachReply).where(CoachReply.user_id == user_id)
    if related_type is not None:
        stmt = stmt.where(CoachReply.related_type == related_type)
    if related_id is not None:
        stmt = stmt.where(CoachReply.related_id == related_id)
    stmt = stmt.order_by(CoachReply.created_at.desc())
    return list(session.exec(stmt).all())


def _learner_ticket_summary(
    ticket: RiskTicket, has_reply: bool, retrieval_method: str | None
) -> LearnerTicketSummary:
    title = ticket.title
    if ticket.source_type == "message":
        title = COACH_REVIEW_TITLE if retrieval_method == COACH_REVIEW_METHOD else "问答风险工单"
    return LearnerTicketSummary(
        id=ticket.id,
        source_type=ticket.source_type,
        title=title,
        risk_level=ticket.risk_level,
        status=ticket_status(ticket, has_reply=has_reply),
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
    )


@router.post("/review-requests", response_model=CoachReviewReceipt)
def submit_coach_review(
    body: CoachReviewRequest, session: Annotated[Session, Depends(get_session)], actor: LearnerUser
) -> CoachReviewReceipt:
    return request_coach_review(session, learner_account_id(actor), body)


@router.get("/tickets", response_model=list[LearnerTicketSummary])
def list_own_risk_tickets(
    session: Annotated[Session, Depends(get_session)], actor: LearnerUser
) -> list[LearnerTicketSummary]:
    rows = session.exec(
        select(RiskTicket, RetrievalLog.retrieval_method)
        .outerjoin(RetrievalLog, (
            (RiskTicket.source_type == "message")
            & (RetrievalLog.id == RiskTicket.source_id)
            & (RetrievalLog.user_id == RiskTicket.user_id)
            & (RetrievalLog.ticket_id == RiskTicket.id)
        ))
        .where(RiskTicket.user_id == learner_account_id(actor))
        .order_by(col(RiskTicket.created_at).desc(), col(RiskTicket.id).desc())
    ).all()
    replied = replied_ticket_ids(session, [ticket for ticket, _ in rows])
    return [_learner_ticket_summary(ticket, ticket.id in replied, method) for ticket, method in rows]


@router.get("/tickets/{ticket_id}", response_model=LearnerTicketDetail)
def read_own_risk_ticket(
    ticket_id: int, session: Annotated[Session, Depends(get_session)], actor: LearnerUser
) -> LearnerTicketDetail:
    ticket = get_own_ticket(session, learner_account_id(actor), ticket_id)
    replies = read_ticket_replies(session, ticket)
    description = ticket.description
    method = None
    if ticket.source_type == "message":
        log = session.get(RetrievalLog, ticket.source_id)
        description = None
        if log is not None and log.user_id == ticket.user_id:
            description = log.query
            if log.ticket_id == ticket.id:
                method = log.retrieval_method
    return LearnerTicketDetail(
        **_learner_ticket_summary(ticket, bool(replies), method).model_dump(),
        description=description,
        replies=replies,
    )
