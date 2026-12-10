from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlmodel import Session, select

from backend.app.core.database import get_session
from backend.app.models.coach_reply import CoachReply
from backend.app.models.risk_ticket import RiskTicket
from backend.app.schemas.coach_reply import CoachReplyCreate, CoachReplyRead
from backend.app.schemas.risk_ticket import RiskTicketDecision

from backend.app.services.access import CoachUser
from backend.app.services.camp_access import (
    assigned_learner_ids, require_coach_learner_access, require_service_coach_access,
    service_coach_learner_ids,
)
from backend.app.services.risk_tickets import record_risk_ticket_decision

router = APIRouter(tags=["admin-coach-replies"])


@router.post("/", response_model=CoachReplyRead)
def create_coach_reply(
    session: Annotated[Session, Depends(get_session)],
    body: CoachReplyCreate,
    actor: CoachUser = None,
) -> CoachReply:
    if actor is not None:
        require_coach_learner_access(session, actor, body.user_id)
        if body.related_type == "risk_ticket":
            ticket = session.get(RiskTicket, body.related_id)
            if ticket is None or ticket.user_id != body.user_id:
                raise HTTPException(status_code=404, detail="risk ticket not found")
            if not 0 < len(body.content.strip()) <= 4000:
                raise HTTPException(status_code=422, detail="reply content must contain 1–4000 characters")
            _, reply = record_risk_ticket_decision(
                session, body.related_id, actor, RiskTicketDecision(action="reply", content=body.content)
            )
            assert reply is not None
            return reply
        elif body.related_type != "general" or body.related_id != 0:
            raise HTTPException(status_code=422, detail="unsupported reply reference")
    row = CoachReply(
        user_id=body.user_id,
        related_type=body.related_type,
        related_id=body.related_id,
        content=body.content,
        coach_name=actor.nickname if actor is not None else body.coach_name,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/", response_model=list[CoachReplyRead])
def list_coach_replies(
    session: Annotated[Session, Depends(get_session)],
    user_id: Optional[int] = Query(default=None),
    related_type: Optional[str] = Query(default=None),
    related_id: Optional[int] = Query(default=None),
    actor: CoachUser = None,
) -> list[CoachReply]:
    stmt = select(CoachReply)
    if actor is not None:
        stmt = stmt.where(CoachReply.user_id.in_(assigned_learner_ids(session, actor)))
        stmt = stmt.where(or_(
            CoachReply.related_type != "risk_ticket",
            CoachReply.user_id.in_(service_coach_learner_ids(session, actor)),
        ))
    if user_id is not None:
        stmt = stmt.where(CoachReply.user_id == user_id)
    if related_type is not None:
        stmt = stmt.where(CoachReply.related_type == related_type)
    if related_id is not None:
        stmt = stmt.where(CoachReply.related_id == related_id)
    stmt = stmt.order_by(CoachReply.created_at.desc())
    return list(session.exec(stmt).all())


@router.get("/{reply_id}", response_model=CoachReplyRead)
def get_coach_reply(
    reply_id: int,
    session: Annotated[Session, Depends(get_session)],
    actor: CoachUser = None,
) -> CoachReply:
    row = session.get(CoachReply, reply_id)
    if row is None:
        raise HTTPException(status_code=404, detail="coach reply not found")
    if actor is not None:
        if row.related_type == "risk_ticket":
            require_service_coach_access(session, actor, row.user_id)
        else:
            require_coach_learner_access(session, actor, row.user_id)
    return row
