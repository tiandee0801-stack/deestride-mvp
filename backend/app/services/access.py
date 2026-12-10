from typing import Annotated

from fastapi import Depends, HTTPException
from sqlmodel import Session

from backend.app.models.user import User
from backend.app.services.auth_constants import COACH_ROLE, is_learner_role
from backend.app.services.auth_sessions import get_current_user, require_coach
from backend.app.services.camp_access import assigned_learner_ids, require_coach_learner_access

CurrentUser = Annotated[User, Depends(get_current_user)]
CoachUser = Annotated[User, Depends(require_coach)]


def require_learner(user: CurrentUser) -> User:
    if not is_learner_role(user.role) or user.id is None:
        raise HTTPException(status_code=403, detail="learner access required")
    return user


LearnerUser = Annotated[User, Depends(require_learner)]


def learner_scope(user: User | None, requested_id: int | None) -> int | None:
    # Trusted in-process legacy callers already supply their own scope. FastAPI
    # always supplies an authenticated actor for endpoints using LearnerUser.
    if user is None:
        return requested_id
    if requested_id is not None and requested_id != user.id:
        raise HTTPException(status_code=404, detail="learner record not found")
    return user.id


def readable_learner_ids(
    session: Session, user: User | None, requested_id: int | None
) -> list[int] | None:
    if user is None:
        return None if requested_id is None else [requested_id]
    if is_learner_role(user.role) and user.id is not None:
        learner_scope(user, requested_id)
        return [user.id]
    if user.role != COACH_ROLE:
        raise HTTPException(status_code=403, detail="learner or coach access required")
    if requested_id is None:
        return assigned_learner_ids(session, user)
    require_coach_learner_access(session, user, requested_id)
    return [requested_id]
