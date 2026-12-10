from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlmodel import Session, select

from backend.app.core.database import get_session
from backend.app.models.training_log import TrainingLog
from backend.app.models.user import User
from backend.app.schemas.training_log import TrainingLogRead
from backend.app.schemas.user import UserRead
from backend.app.services.user_display import build_learner_display_name

from backend.app.services.access import CoachUser
from backend.app.services.camp_access import assigned_learner_ids, require_coach_learner_access

router = APIRouter(tags=["admin-training-logs"])


@router.get("/")
def list_admin_training_logs(
    session: Annotated[Session, Depends(get_session)],
    user_id: Optional[int] = Query(default=None),
    q: Optional[str] = Query(default=None),
    actor: CoachUser = None,
) -> list[dict[str, Any]]:
    stmt = select(TrainingLog)
    if actor is not None:
        stmt = stmt.where(TrainingLog.user_id.in_(assigned_learner_ids(session, actor)))
    if user_id is not None:
        stmt = stmt.where(TrainingLog.user_id == user_id)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            or_(TrainingLog.title.like(like), TrainingLog.content.like(like))
        )
    stmt = stmt.order_by(TrainingLog.created_at.desc())
    rows = list(session.exec(stmt).all())

    out: list[dict[str, Any]] = []
    for row in rows:
        user = session.get(User, row.user_id)
        item = TrainingLogRead.model_validate(row).model_dump()
        item["user_nickname"] = user.nickname if user else None
        item["user_phone"] = user.phone if user else None
        item["display_user_name"] = build_learner_display_name(user, row.user_id)
        out.append(item)
    return out


@router.get("/{log_id}")
def get_admin_training_log(
    log_id: int,
    session: Annotated[Session, Depends(get_session)],
    actor: CoachUser = None,
) -> dict[str, Any]:
    record = session.get(TrainingLog, log_id)
    if record is None:
        raise HTTPException(status_code=404, detail="training log not found")

    if actor is not None:
        require_coach_learner_access(session, actor, record.user_id)
    user = session.get(User, record.user_id)
    return {
        "log": TrainingLogRead.model_validate(record).model_dump(),
        "user": UserRead.model_validate(user).model_dump() if user else None,
    }
