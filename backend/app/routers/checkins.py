from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from backend.app.core.database import get_session
from backend.app.models.checkin import Checkin
from backend.app.schemas.checkin import CheckinCreate, CheckinRead

from backend.app.services.access import CurrentUser, LearnerUser, learner_scope, readable_learner_ids

router = APIRouter(tags=["checkins"])


def _risk_level_from_pain_score(pain_score: Optional[int]) -> str:
    if pain_score is None:
        return "normal"
    if pain_score >= 7:
        return "high"
    if pain_score >= 4:
        return "medium"
    return "normal"


@router.post("/", response_model=CheckinRead)
def create_checkin(
    session: Annotated[Session, Depends(get_session)],
    body: CheckinCreate,
    actor: LearnerUser = None,
) -> Checkin:
    risk_level = _risk_level_from_pain_score(body.pain_score)
    row = Checkin(
        user_id=learner_scope(actor, body.user_id),
        training_day=body.training_day,
        pain_score=body.pain_score,
        mood=body.mood,
        note=body.note,
        risk_level=risk_level,
        checkin_date=body.checkin_date or date.today().isoformat(),
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/", response_model=list[CheckinRead])
def list_checkins(
    session: Annotated[Session, Depends(get_session)],
    user_id: Optional[int] = Query(default=None),
    actor: CurrentUser = None,
) -> list[Checkin]:
    ids = readable_learner_ids(session, actor, user_id)
    stmt = select(Checkin)
    if ids is not None:
        stmt = stmt.where(Checkin.user_id.in_(ids))
    stmt = stmt.order_by(Checkin.created_at.desc())
    return list(session.exec(stmt).all())
