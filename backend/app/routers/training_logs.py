from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from backend.app.core.database import get_session
from backend.app.models.training_log import TrainingLog
from backend.app.schemas.training_log import TrainingLogCreate, TrainingLogRead
from backend.app.services.training_log_risk import maybe_create_training_log_ticket

from backend.app.services.access import LearnerUser, learner_scope

router = APIRouter(tags=["training-logs"])


@router.post("/", response_model=TrainingLogRead)
def create_training_log(
    session: Annotated[Session, Depends(get_session)],
    body: TrainingLogCreate,
    actor: LearnerUser = None,
) -> TrainingLog:
    row = TrainingLog(
        user_id=learner_scope(actor, body.user_id),
        title=body.title,
        content=body.content,
        media_url=body.media_url,
        pain_before=body.pain_before,
        pain_after=body.pain_after,
        swelling_change=body.swelling_change or "none",
        instability_status=body.instability_status or "none",
        completion_status=body.completion_status or "completed",
        stage=body.stage or "recover",
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    maybe_create_training_log_ticket(session, row)
    return row


@router.get("/", response_model=list[TrainingLogRead])
def list_training_logs(
    session: Annotated[Session, Depends(get_session)],
    user_id: int | None = Query(default=None),
    actor: LearnerUser = None,
) -> list[TrainingLog]:
    user_id = learner_scope(actor, user_id)
    if user_id is None or user_id <= 0:
        raise HTTPException(
            status_code=400,
            detail="user_id query parameter is required",
        )
    stmt = (
        select(TrainingLog)
        .where(TrainingLog.user_id == user_id)
        .order_by(TrainingLog.created_at.desc())
    )
    return list(session.exec(stmt).all())
