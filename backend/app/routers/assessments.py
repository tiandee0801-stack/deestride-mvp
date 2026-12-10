from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select

from backend.app.core.database import get_session
from backend.app.models.assessment import Assessment
from backend.app.models.user import User
from backend.app.schemas.assessment import AssessmentCreate, AssessmentRead
from backend.app.services.user_display import build_learner_display_name

from backend.app.services.access import CurrentUser, LearnerUser, learner_scope, readable_learner_ids

router = APIRouter(tags=["assessments"])


def _load_users(session: Session, rows: list[Assessment]) -> dict[int, User]:
    user_ids = {row.user_id for row in rows if row.user_id is not None and row.user_id > 0}
    if not user_ids:
        return {}
    users = session.exec(select(User).where(User.id.in_(user_ids))).all()
    return {user.id: user for user in users}  # type: ignore[misc]


def _serialize_assessment(row: Assessment, users: dict[int, User]) -> dict[str, Any]:
    user = users.get(row.user_id)
    item = AssessmentRead.model_validate(row).model_dump()
    item["user_nickname"] = user.nickname if user else None
    item["user_phone"] = user.phone if user else None
    item["display_user_name"] = build_learner_display_name(user, row.user_id)
    return item


@router.post("/", response_model=AssessmentRead)
def create_assessment(
    session: Annotated[Session, Depends(get_session)],
    body: AssessmentCreate,
    actor: LearnerUser = None,
) -> Assessment:
    row = Assessment(
        user_id=learner_scope(actor, body.user_id),
        assessment_type=body.assessment_type,
        score=body.score,
        result_summary=body.result_summary,
        risk_flag=body.risk_flag,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@router.get("/")
def list_assessments(
    session: Annotated[Session, Depends(get_session)],
    user_id: Optional[int] = Query(default=None),
    actor: CurrentUser = None,
) -> list[dict[str, Any]]:
    if user_id is not None and user_id <= 0:
        raise HTTPException(status_code=400, detail="user_id must be a positive integer")
    ids = readable_learner_ids(session, actor, user_id)
    stmt = select(Assessment)
    if ids is not None:
        stmt = stmt.where(Assessment.user_id.in_(ids))
    stmt = stmt.order_by(Assessment.created_at.desc())
    rows = list(session.exec(stmt).all())
    users = _load_users(session, rows)
    return [_serialize_assessment(row, users) for row in rows]
