from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel import Session

from backend.app.core.database import get_session
from backend.app.schemas.delivery import (
    DeliveryRead, FeedbackCreate, FeedbackPhase, ReportCreate, TaskCreate,
)
from backend.app.services.access import CoachUser, LearnerUser
from backend.app.services.camp_access import learner_account_id
from backend.app.services.delivery import (
    assign_delivery_task,
    complete_lesson,
    read_delivery,
    review_delivery_task,
    save_delivery_feedback,
)

router = APIRouter(tags=["delivery"])
DatabaseSession = Annotated[Session, Depends(get_session)]


@router.get("/me", response_model=DeliveryRead)
def my_delivery(session: DatabaseSession, learner: LearnerUser) -> DeliveryRead:
    return read_delivery(session, learner_account_id(learner))


@router.put("/me/lessons/{lesson_id}/completion", response_model=DeliveryRead)
def mark_lesson_complete(
    lesson_id: int, session: DatabaseSession, learner: LearnerUser
) -> DeliveryRead:
    return complete_lesson(session, learner_account_id(learner), lesson_id)


@router.put("/me/tasks/{task_id}/feedback/{phase}", response_model=DeliveryRead)
def write_feedback(
    task_id: int,
    phase: FeedbackPhase,
    data: FeedbackCreate,
    session: DatabaseSession,
    learner: LearnerUser,
) -> DeliveryRead:
    return save_delivery_feedback(session, learner_account_id(learner), task_id, phase, data)


@router.get("/learners/{learner_id}", response_model=DeliveryRead)
def assigned_learner_delivery(
    learner_id: int, session: DatabaseSession, coach: CoachUser
) -> DeliveryRead:
    return read_delivery(session, learner_id, coach=coach)


@router.post("/learners/{learner_id}/tasks", response_model=DeliveryRead)
def assign_task(
    learner_id: int, data: TaskCreate, session: DatabaseSession, coach: CoachUser
) -> DeliveryRead:
    return assign_delivery_task(session, coach, learner_id, data)


@router.post("/learners/{learner_id}/tasks/{task_id}/reports", response_model=DeliveryRead)
def write_report(
    learner_id: int, task_id: int, data: ReportCreate, session: DatabaseSession, coach: CoachUser
) -> DeliveryRead:
    return review_delivery_task(session, coach, learner_id, task_id, data)
