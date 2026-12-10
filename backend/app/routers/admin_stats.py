from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, or_
from sqlmodel import Session, select

from backend.app.core.database import get_session
from backend.app.models.assessment import Assessment
from backend.app.models.checkin import Checkin
from backend.app.models.coach_reply import CoachReply
from backend.app.models.risk_ticket import RiskTicket
from backend.app.models.training_log import TrainingLog
from backend.app.models.user import User

from backend.app.services.access import CoachUser
from backend.app.services.camp_access import assigned_learner_ids, service_coach_learner_ids

router = APIRouter(tags=["admin-stats"])


def _count_rows(session: Session, model: type, *where_clauses) -> int:
    stmt = select(func.count(model.id))  # type: ignore[arg-type]
    for clause in where_clauses:
        stmt = stmt.where(clause)
    return int(session.exec(stmt).one())


@router.get("/overview")
def get_stats_overview(
    session: Annotated[Session, Depends(get_session)],
    actor: CoachUser = None,
) -> dict[str, Any]:
    learner_ids = None if actor is None else assigned_learner_ids(session, actor)
    risk_learner_ids = None if actor is None else service_coach_learner_ids(session, actor)

    def count(model: type, *conditions) -> int:
        if learner_ids is not None:
            owner_column = User.id if model is User else model.user_id
            conditions = (owner_column.in_(learner_ids), *conditions)
        if risk_learner_ids is not None and model is RiskTicket:
            conditions = (RiskTicket.user_id.in_(risk_learner_ids), *conditions)
        if risk_learner_ids is not None and model is CoachReply:
            conditions = (or_(
                CoachReply.related_type != "risk_ticket", CoachReply.user_id.in_(risk_learner_ids)
            ), *conditions)
        return _count_rows(session, model, *conditions)

    users_total = count(User)
    checkins_total = count(Checkin)
    assessments_total = count(Assessment)
    training_logs_total = count(TrainingLog)
    coach_replies_total = count(CoachReply)

    risk_total = count(RiskTicket)
    risk_open = count(RiskTicket, RiskTicket.status == "open")
    risk_processing = count(RiskTicket, RiskTicket.status == "processing")
    risk_closed = count(RiskTicket, RiskTicket.status == "closed")
    risk_high = count(RiskTicket, RiskTicket.risk_level == "high")
    risk_medium = count(RiskTicket, RiskTicket.risk_level == "medium")
    risk_normal = count(RiskTicket, RiskTicket.risk_level == "normal")

    return {
        "users": {"total": users_total},
        "checkins": {"total": checkins_total},
        "assessments": {"total": assessments_total},
        "training_logs": {"total": training_logs_total},
        "risk_tickets": {
            "total": risk_total,
            "open": risk_open,
            "processing": risk_processing,
            "closed": risk_closed,
            "high": risk_high,
            "medium": risk_medium,
            "normal": risk_normal,
        },
        "coach_replies": {"total": coach_replies_total},
    }
