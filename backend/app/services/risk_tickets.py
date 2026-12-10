from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import or_, update
from sqlmodel import Session, select

from backend.app.models.coach_reply import CoachReply
from backend.app.models.retrieval_log import RetrievalLog
from backend.app.models.risk_ticket import RiskTicket
from backend.app.models.user import User
from backend.app.schemas.risk_ticket import CoachReviewReceipt, CoachReviewRequest, RiskTicketDecision, TicketStatus
from backend.app.services.camp_access import _lock_learner, require_service_coach_access
from backend.app.services.delivery import authorize_delivery_task


COACH_REVIEW_TITLE = "训练调整复核"
COACH_REVIEW_METHOD = "coach_review"
_MAX_REVIEW_QUESTION_LENGTH = 1000


def ticket_status(ticket: RiskTicket, *, has_reply: bool = False) -> TicketStatus:
    if ticket.status == "closed":
        return "closed"
    if has_reply:
        return "replied"
    if ticket.status in {"processing", "in_progress", "replied", "resolved"}:
        return "processing"
    return "open"


def replied_ticket_ids(session: Session, tickets: list[RiskTicket]) -> set[int]:
    links = {(ticket.user_id, ticket.id) for ticket in tickets if ticket.id is not None}
    if not links:
        return set()
    rows = session.exec(
        select(CoachReply.user_id, CoachReply.related_id)
        .where(
            CoachReply.related_type == "risk_ticket",
            CoachReply.related_id.in_({ticket_id for _, ticket_id in links}),
        )
        .distinct()
    ).all()
    return {ticket_id for user_id, ticket_id in rows if (user_id, ticket_id) in links}


def read_ticket_replies(session: Session, ticket: RiskTicket) -> list[CoachReply]:
    return list(session.exec(
        select(CoachReply)
        .where(
            CoachReply.user_id == ticket.user_id,
            CoachReply.related_type == "risk_ticket",
            CoachReply.related_id == ticket.id,
        )
        .order_by(CoachReply.created_at, CoachReply.id)
    ).all())


def get_own_ticket(session: Session, learner_id: int, ticket_id: int) -> RiskTicket:
    ticket = session.exec(select(RiskTicket).where(
        RiskTicket.id == ticket_id,
        RiskTicket.user_id == learner_id,
    )).first()
    if ticket is None:
        raise HTTPException(status_code=404, detail="risk ticket not found")
    return ticket


def request_coach_review(
    session: Session, learner_id: int, request: CoachReviewRequest
) -> CoachReviewReceipt:
    _lock_learner(session, learner_id)
    log = session.exec(select(RetrievalLog).where(
        RetrievalLog.id == request.log_id,
        RetrievalLog.user_id == learner_id,
        or_(RetrievalLog.conversation_id.is_(None), RetrievalLog.conversation_id >= 0),
    )).first()
    if log is None:
        raise HTTPException(status_code=404, detail="找不到该问答记录")
    if log.retrieval_method != COACH_REVIEW_METHOD:
        raise HTTPException(status_code=409, detail="该问答记录不支持申请训练调整复核")

    task = None
    if request.training_task_id is not None:
        task = authorize_delivery_task(
            session, learner_id=learner_id, task_id=request.training_task_id, write=True
        )

    if log.ticket_id is not None:
        ticket = session.get(RiskTicket, log.ticket_id)
        if (
            ticket is None or ticket.user_id != learner_id
            or ticket.source_type != "message" or ticket.source_id != log.id
        ):
            raise HTTPException(status_code=409, detail="问答记录已有其他工单关联")
        receipt = CoachReviewReceipt(
            ticket_id=ticket.id,
            status=ticket_status(ticket, has_reply=bool(read_ticket_replies(session, ticket))),
            created=False,
        )
        session.commit()
        return receipt

    description = f"学员提交的问题：{log.query[:_MAX_REVIEW_QUESTION_LENGTH]}"
    if task is not None:
        description += f"\n学员当前选择的训练任务（#{task.id}）：{task.title}"
    ticket = RiskTicket(
        user_id=learner_id,
        source_type="message",
        source_id=request.log_id,
        title=COACH_REVIEW_TITLE,
        description=description,
        risk_level="low",
        status="open",
    )
    session.add(ticket)
    session.flush()
    ticket_id = ticket.id
    log.ticket_id = ticket_id
    session.commit()
    return CoachReviewReceipt(ticket_id=ticket_id, status="open", created=True)


def lock_assigned_ticket(session: Session, ticket_id: int, actor: User) -> RiskTicket:
    learner_id = session.exec(select(RiskTicket.user_id).where(RiskTicket.id == ticket_id)).first()
    if learner_id is None:
        raise HTTPException(status_code=404, detail="risk ticket not found")
    require_service_coach_access(session, actor, learner_id, for_update=True)
    # Serialize replies and closures after acquiring the service scope lock.
    session.exec(
        update(RiskTicket)
        .where(RiskTicket.id == ticket_id)
        .values(updated_at=RiskTicket.updated_at)
        .execution_options(synchronize_session=False)
    )
    ticket = session.get(RiskTicket, ticket_id, populate_existing=True)
    if ticket is None:
        raise HTTPException(status_code=404, detail="risk ticket not found")
    return ticket


def record_risk_ticket_decision(
    session: Session, ticket_id: int, actor: User, decision: RiskTicketDecision
) -> tuple[RiskTicket, CoachReply | None]:
    ticket = lock_assigned_ticket(session, ticket_id, actor)

    if ticket.status == "closed":
        if decision.action == "close":
            session.commit()
            return ticket, None
        raise HTTPException(status_code=409, detail="closed ticket cannot receive a reply")

    reply = None
    if decision.action == "reply":
        previous = session.exec(
            select(CoachReply)
            .where(
                CoachReply.user_id == ticket.user_id,
                CoachReply.related_type == "risk_ticket",
                CoachReply.related_id == ticket_id,
            )
            .order_by(CoachReply.id.desc())
            .limit(1)
        ).first()
        if (
            ticket.status == "replied"
            and previous is not None
            and previous.content == decision.content
            and previous.coach_name == actor.nickname
        ):
            session.commit()
            return ticket, previous
        reply = CoachReply(
            user_id=ticket.user_id,
            related_type="risk_ticket",
            related_id=ticket_id,
            content=decision.content or "",
            coach_name=actor.nickname,
        )
        session.add(reply)
        ticket.status = "replied"
    else:
        ticket.status = "closed"

    ticket.updated_at = datetime.now(timezone.utc)
    session.add(ticket)
    session.commit()
    return ticket, reply
