from datetime import datetime, timezone
from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from backend.app.core.database import get_session
from backend.app.models.risk_ticket import RiskTicket
from backend.app.models.user import User
from backend.app.schemas.risk_ticket import (
    RiskTicketCreate, RiskTicketDecision, RiskTicketDetail, RiskTicketRead, RiskTicketUpdate,
)
from backend.app.services.user_display import build_learner_display_name

from backend.app.services.access import CoachUser
from backend.app.services.camp_access import require_service_coach_access, service_coach_learner_ids
from backend.app.services.risk_tickets import (
    lock_assigned_ticket, read_ticket_replies, record_risk_ticket_decision, replied_ticket_ids, ticket_status,
)

router = APIRouter(tags=["admin-risk-tickets"])


def _serialize_risk_ticket(
    row: RiskTicket,
    users: dict[int, User],
    *,
    has_reply: bool = False,
) -> dict[str, Any]:
    user = users.get(row.user_id)
    item = RiskTicketRead.model_validate(row).model_dump()
    item["status"] = ticket_status(row, has_reply=has_reply)
    item["user_nickname"] = user.nickname if user else None
    item["user_phone"] = user.phone if user else None
    item["display_user_name"] = build_learner_display_name(user, row.user_id)
    return item


def _load_users(session: Session, rows: list[RiskTicket]) -> dict[int, User]:
    user_ids = {row.user_id for row in rows if row.user_id is not None and row.user_id > 0}
    if not user_ids:
        return {}
    users = session.exec(select(User).where(User.id.in_(user_ids))).all()
    return {user.id: user for user in users}  # type: ignore[misc]


@router.get("/")
def list_risk_tickets(
    session: Annotated[Session, Depends(get_session)],
    user_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    risk_level: Optional[str] = Query(default=None),
    actor: CoachUser = None,
) -> list[dict[str, Any]]:
    stmt = select(RiskTicket)
    if actor is not None:
        stmt = stmt.where(RiskTicket.user_id.in_(service_coach_learner_ids(session, actor)))
    if user_id is not None:
        stmt = stmt.where(RiskTicket.user_id == user_id)
    if risk_level is not None:
        stmt = stmt.where(RiskTicket.risk_level == risk_level)
    stmt = stmt.order_by(RiskTicket.created_at.desc())
    rows = list(session.exec(stmt).all())
    replied = replied_ticket_ids(session, rows)
    if status is not None:
        status = {"pending": "open", "in_progress": "processing", "resolved": "replied"}.get(status, status)
        rows = [row for row in rows if ticket_status(row, has_reply=row.id in replied) == status]
    users = _load_users(session, rows)
    return [_serialize_risk_ticket(row, users, has_reply=row.id in replied) for row in rows]


@router.post("/", response_model=RiskTicketRead)
def create_risk_ticket(
    session: Annotated[Session, Depends(get_session)],
    body: RiskTicketCreate,
    actor: CoachUser = None,
) -> RiskTicket:
    if actor is not None:
        require_service_coach_access(session, actor, body.user_id, for_update=True)
        if body.source_type != "manual" or body.source_id not in {None, 0}:
            raise HTTPException(status_code=422, detail="manual tickets cannot reference a source")
        if body.status not in {"open", "pending"}:
            raise HTTPException(status_code=422, detail="new manual tickets must be open")
    source_id = 0 if body.source_id is None else body.source_id
    row = RiskTicket(
        user_id=body.user_id,
        source_type=body.source_type,
        source_id=source_id,
        title=body.title,
        description=body.description,
        risk_level=body.risk_level,
        status=body.status,
        assigned_to=body.assigned_to,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/{ticket_id}", response_model=RiskTicketDetail)
def get_risk_ticket(
    ticket_id: int,
    session: Annotated[Session, Depends(get_session)],
    actor: CoachUser = None,
) -> dict[str, Any]:
    row = session.get(RiskTicket, ticket_id)
    if row is None:
        raise HTTPException(status_code=404, detail="risk ticket not found")
    if actor is not None:
        require_service_coach_access(session, actor, row.user_id)
    users = _load_users(session, [row])
    replies = read_ticket_replies(session, row)
    return {**_serialize_risk_ticket(row, users, has_reply=bool(replies)), "replies": replies}


@router.post("/{ticket_id}/decision", response_model=RiskTicketDetail)
def decide_risk_ticket(
    ticket_id: int,
    body: RiskTicketDecision,
    session: Annotated[Session, Depends(get_session)],
    actor: CoachUser,
) -> dict[str, Any]:
    row, _ = record_risk_ticket_decision(session, ticket_id, actor, body)
    users = _load_users(session, [row])
    replies = read_ticket_replies(session, row)
    return {**_serialize_risk_ticket(row, users, has_reply=bool(replies)), "replies": replies}


@router.put("/{ticket_id}", response_model=RiskTicketRead)
def update_risk_ticket(
    ticket_id: int,
    session: Annotated[Session, Depends(get_session)],
    body: RiskTicketUpdate,
    actor: CoachUser = None,
) -> RiskTicket:
    changes = body.model_dump(exclude_unset=True)
    if actor is not None:
        if body.status == "closed":
            if changes != {"status": "closed"}:
                raise HTTPException(status_code=422, detail="close a ticket separately from edits")
            row, _ = record_risk_ticket_decision(session, ticket_id, actor, RiskTicketDecision(action="close"))
            return row
        row = lock_assigned_ticket(session, ticket_id, actor)
        if body.status is not None:
            if body.status not in {"processing", "in_progress"}:
                raise HTTPException(status_code=422, detail="ticket status must follow a decision")
            effective_status = ticket_status(row, has_reply=bool(read_ticket_replies(session, row)))
            if effective_status == "closed":
                raise HTTPException(status_code=409, detail="closed ticket cannot be reopened")
            # Older clients may send this after submitting a reply. Preserve the reply state.
            changes["status"] = "replied" if effective_status == "replied" else "processing"
    else:
        row = session.get(RiskTicket, ticket_id)
        if row is None:
            raise HTTPException(status_code=404, detail="risk ticket not found")
    for key, value in changes.items():
        if value is not None:
            setattr(row, key, value)
    row.updated_at = datetime.now(timezone.utc)
    session.add(row)
    session.commit()
    session.refresh(row)
    return row
