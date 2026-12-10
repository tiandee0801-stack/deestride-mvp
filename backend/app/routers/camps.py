from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session

from backend.app.core.database import get_session
from backend.app.models.user import User
from backend.app.schemas.camps import Camp, DecisionCreate, LearnerCampsRead, ScreeningUpdate
from backend.app.services.auth_sessions import get_current_user, require_coach
from backend.app.services.camp_access import (
    apply_for_camp,
    decide_camp,
    learner_account_id,
    read_learner_camps,
    require_coach_learner_access,
    submit_screening,
)

router = APIRouter(tags=["camps"])


@router.get("/me", response_model=LearnerCampsRead)
def get_own_camps(
    session: Annotated[Session, Depends(get_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> LearnerCampsRead:
    return read_learner_camps(session, learner_account_id(user))


@router.put("/me/screening", response_model=LearnerCampsRead)
def save_own_screening(
    data: ScreeningUpdate,
    session: Annotated[Session, Depends(get_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> LearnerCampsRead:
    return submit_screening(session, user, data)


@router.post("/me/{camp}/applications", response_model=LearnerCampsRead)
def apply_to_camp(
    camp: Camp,
    session: Annotated[Session, Depends(get_session)],
    user: Annotated[User, Depends(get_current_user)],
) -> LearnerCampsRead:
    return apply_for_camp(session, user, camp)


@router.get("/learners/{learner_id}", response_model=LearnerCampsRead)
def get_assigned_learner(
    learner_id: int,
    session: Annotated[Session, Depends(get_session)],
    coach: Annotated[User, Depends(require_coach)],
) -> LearnerCampsRead:
    require_coach_learner_access(session, coach, learner_id)
    return read_learner_camps(session, learner_id)


@router.post("/learners/{learner_id}/{camp}/decisions", response_model=LearnerCampsRead)
def submit_camp_decision(
    learner_id: int,
    camp: Camp,
    data: DecisionCreate,
    session: Annotated[Session, Depends(get_session)],
    coach: Annotated[User, Depends(require_coach)],
) -> LearnerCampsRead:
    return decide_camp(session, coach, learner_id, camp, data)
