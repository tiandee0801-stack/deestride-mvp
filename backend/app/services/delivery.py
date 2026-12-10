import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlmodel import Session, select

from backend.app.models.camps import CampEnrollment, LearnerDossier, utc_now
from backend.app.models.delivery import (
    DeliveryFeedback,
    DeliveryLesson,
    DeliveryLessonCompletion,
    DeliveryReport,
    DeliveryTask,
)
from backend.app.models.user import User
from backend.app.schemas.camps import Camp, CampState
from backend.app.schemas.delivery import (
    DeliveryRead,
    FeedbackCreate,
    FeedbackPhase,
    FeedbackRead,
    LessonRead,
    ReportCreate,
    ReportDecision,
    ReportRead,
    TaskCreate,
    TaskRead,
)
from backend.app.services.camp_access import (
    _lock_learner, require_coach_learner_access, require_service_coach_access, third_camp_coach_scope,
)


@dataclass(frozen=True)
class DeliveryAccess:
    foundation: bool = False
    rebuild: bool = False
    return_active: bool = False
    return_coach_id: int | None = None

    def allows_task(self, camp: str) -> bool:
        if camp == Camp.FOUNDATION:
            return self.foundation
        if camp == Camp.REBUILD:
            return self.rebuild
        return camp == Camp.RETURN_TO_SPORT and self.return_coach_id is not None

    def allows_lesson(self, lesson: DeliveryLesson) -> bool:
        return (
            lesson.camp == Camp.FOUNDATION and self.foundation
        ) or (
            lesson.camp == Camp.REBUILD
            and (self.rebuild or (self.return_coach_id is not None and lesson.shared_with_return))
        )


def _access(session: Session, learner_id: int) -> DeliveryAccess:
    dossier = session.get(LearnerDossier, learner_id, populate_existing=True)
    if dossier is None or not dossier.training_clearance:
        return DeliveryAccess()

    states = {
        row.camp: row.state
        for row in session.exec(
            select(CampEnrollment)
            .where(CampEnrollment.learner_id == learner_id)
            .execution_options(populate_existing=True)
        )
    }
    base = states.get(Camp.FOUNDATION, CampState.AVAILABLE)
    if base != CampState.PASSED:
        return DeliveryAccess(foundation=base == CampState.AVAILABLE)

    return_active, return_coach = third_camp_coach_scope(session, learner_id)
    return DeliveryAccess(
        foundation=True,
        rebuild=states.get(Camp.REBUILD) == CampState.ACTIVE,
        return_active=return_active,
        return_coach_id=return_coach,
    )


def _catalog(session: Session, access: DeliveryAccess) -> list[DeliveryLesson]:
    current: dict[str, DeliveryLesson] = {}
    for row in session.exec(
        select(DeliveryLesson)
        .where(DeliveryLesson.published.is_(True))
        .order_by(DeliveryLesson.code, DeliveryLesson.version.desc())
    ):
        current.setdefault(row.code, row)
    return [row for row in current.values() if access.allows_lesson(row)]


def _lesson_for_write(
    session: Session, access: DeliveryAccess, lesson_id: int
) -> DeliveryLesson:
    row = next((item for item in _catalog(session, access) if item.id == lesson_id), None)
    if row is None:
        raise HTTPException(status_code=404, detail="当前没有这门课程的使用权限")
    return row


def _can_coach_read(task: DeliveryTask, coach: User | None, access: DeliveryAccess) -> bool:
    if coach is None or task.camp != Camp.RETURN_TO_SPORT:
        return True
    if access.return_active:
        return coach.id == access.return_coach_id
    return coach.id == task.coach_id


def _task_active(task: DeliveryTask, access: DeliveryAccess) -> bool:
    if task.camp == Camp.RETURN_TO_SPORT:
        return access.return_coach_id == task.coach_id
    return access.allows_task(task.camp)


def delivery_task_is_active(session: Session, task: DeliveryTask) -> bool:
    return _task_active(task, _access(session, task.learner_id))


def authorize_delivery_task(
    session: Session,
    *,
    learner_id: int,
    task_id: int,
    coach: User | None = None,
    write: bool = False,
) -> DeliveryTask:
    if coach is not None:
        if write:
            require_service_coach_access(session, coach, learner_id, for_update=True)
        else:
            require_coach_learner_access(session, coach, learner_id)
    elif write:
        _lock_learner(session, learner_id)
    task = session.get(DeliveryTask, task_id, populate_existing=True)
    if task is None or task.learner_id != learner_id:
        raise HTTPException(status_code=404, detail="找不到该训练任务")
    access = _access(session, learner_id) if write or coach is not None else DeliveryAccess()
    if not _can_coach_read(task, coach, access):
        raise HTTPException(status_code=404, detail="找不到该训练任务")
    if write and not _task_active(task, access):
        raise HTTPException(status_code=409, detail="当前训练许可或训练营权限不足")
    return task


def _task_read(
    task: DeliveryTask,
    feedback: list[DeliveryFeedback],
    reports: list[DeliveryReport],
    can_submit: bool,
    can_review: bool,
) -> TaskRead:
    assert task.id is not None
    revisions = {(row.phase, row.revision): FeedbackRead.model_validate(row) for row in feedback}
    latest_feedback = {row.phase: revisions[(row.phase, row.revision)] for row in feedback}
    latest_version = reports[0].version if reports else None
    return TaskRead(
        id=task.id,
        lesson_id=task.lesson_id,
        lesson_title=task.lesson_title,
        lesson_version=task.lesson_version,
        camp=task.camp,
        title=task.title,
        instructions=task.instructions,
        assigned_at=task.assigned_at,
        can_submit=can_submit,
        can_review=can_review,
        allows_limited_calf=task.allows_limited_calf,
        feedback=[latest_feedback[p] for p in FeedbackPhase if p in latest_feedback],
        reports=[
            ReportRead(
                version=report.version,
                decision=report.decision,
                summary=report.summary,
                created_at=report.created_at,
                is_current=(
                    can_submit
                    and report.version == latest_version
                    and report.evidence_revision == task.evidence_revision
                ),
                feedback=[
                    revisions[(phase, revision)]
                    for phase, revision in json.loads(report.feedback_revisions).items()
                ],
            )
            for report in reports
        ],
    )


def read_delivery(
    session: Session, learner_id: int, *, coach: User | None = None
) -> DeliveryRead:
    if coach is not None:
        require_coach_learner_access(session, coach, learner_id)
    access = _access(session, learner_id)
    can_manage = coach is not None and (
        not access.return_active or coach.id == access.return_coach_id
    )
    can_assign_personal_task = can_manage and coach.id == access.return_coach_id
    completed_at = {
        row.lesson_id: row.completed_at
        for row in session.exec(
            select(DeliveryLessonCompletion).where(
                DeliveryLessonCompletion.learner_id == learner_id
            )
        )
    }
    lessons = [
        LessonRead(
            id=row.id, camp=row.camp, title=row.title, body=row.body,
            version=row.version, completed_at=completed_at.get(row.id),
        )
        for row in _catalog(session, access)
        if row.id is not None and (
            coach is None
            or row.camp != Camp.REBUILD
            or access.rebuild
            or coach.id == access.return_coach_id
        )
    ]
    tasks = [
        task for task in session.exec(
            select(DeliveryTask)
            .where(DeliveryTask.learner_id == learner_id)
            .order_by(DeliveryTask.id.desc())
        )
        if _can_coach_read(task, coach, access)
    ]
    feedback: dict[int, list[DeliveryFeedback]] = defaultdict(list)
    reports: dict[int, list[DeliveryReport]] = defaultdict(list)
    if tasks:
        ids = [row.id for row in tasks]
        for row in session.exec(
            select(DeliveryFeedback)
            .where(DeliveryFeedback.task_id.in_(ids))
            .order_by(DeliveryFeedback.phase, DeliveryFeedback.revision)
        ):
            feedback[row.task_id].append(row)
        for row in session.exec(
            select(DeliveryReport)
            .where(DeliveryReport.task_id.in_(ids))
            .order_by(DeliveryReport.version.desc())
        ):
            reports[row.task_id].append(row)

    return DeliveryRead(
        learner_id=learner_id,
        can_assign_task=can_manage and (bool(lessons) or can_assign_personal_task),
        can_assign_personal_task=can_assign_personal_task,
        lessons=lessons,
        tasks=[
            _task_read(
                task, feedback[task.id], reports[task.id],
                can_submit=_task_active(task, access),
                can_review=can_manage and _task_active(task, access),
            )
            for task in tasks
        ],
    )


def _save_delivery(
    session: Session, learner_id: int, coach: User | None = None
) -> DeliveryRead:
    session.flush()
    result = read_delivery(session, learner_id, coach=coach)
    session.commit()
    return result


def complete_lesson(session: Session, learner_id: int, lesson_id: int) -> DeliveryRead:
    _lock_learner(session, learner_id)
    _lesson_for_write(session, _access(session, learner_id), lesson_id)
    if session.get(DeliveryLessonCompletion, (learner_id, lesson_id)) is None:
        session.add(DeliveryLessonCompletion(learner_id=learner_id, lesson_id=lesson_id))
    return _save_delivery(session, learner_id)


def assign_delivery_task(
    session: Session, coach: User, learner_id: int, data: TaskCreate
) -> DeliveryRead:
    assignment = require_service_coach_access(session, coach, learner_id, for_update=True)
    access = _access(session, learner_id)
    lesson = (
        _lesson_for_write(session, access, data.lesson_id)
        if data.lesson_id is not None else None
    )
    camp = Camp.RETURN_TO_SPORT if access.return_active or lesson is None else lesson.camp
    if camp == Camp.RETURN_TO_SPORT and access.return_coach_id != assignment.coach_id:
        raise HTTPException(status_code=403, detail="只有第三营当前负责教练可以分配陪跑任务")
    request_id = str(data.request_id) if data.request_id is not None else None
    if request_id is not None:
        existing = session.exec(
            select(DeliveryTask).where(
                DeliveryTask.learner_id == learner_id,
                DeliveryTask.coach_id == assignment.coach_id,
                DeliveryTask.request_id == request_id,
            )
        ).first()
        if existing is not None:
            if (
                existing.lesson_id != data.lesson_id
                or existing.title != data.title
                or existing.instructions != data.instructions
            ):
                raise HTTPException(status_code=409, detail="任务提交编号已经使用")
            return _save_delivery(session, learner_id, coach)
    session.add(DeliveryTask(
        learner_id=learner_id,
        coach_id=assignment.coach_id,
        request_id=request_id,
        camp=camp,
        lesson_id=lesson.id if lesson is not None else None,
        lesson_title=lesson.title if lesson is not None else None,
        lesson_version=lesson.version if lesson is not None else None,
        title=data.title,
        instructions=data.instructions,
        allows_limited_calf=(
            lesson is not None
            and lesson.camp == Camp.REBUILD
            and lesson.allows_limited_calf
        ),
    ))
    return _save_delivery(session, learner_id, coach)


def _latest_feedback(session: Session, task_id: int) -> dict[FeedbackPhase, DeliveryFeedback]:
    return {
        FeedbackPhase(row.phase): row for row in session.exec(
            select(DeliveryFeedback)
            .where(DeliveryFeedback.task_id == task_id)
            .order_by(DeliveryFeedback.revision)
        )
    }


def _as_utc(timestamp: datetime) -> datetime:
    return (
        timestamp.astimezone(timezone.utc)
        if timestamp.tzinfo is not None else timestamp.replace(tzinfo=timezone.utc)
    )


def _t3_is_next_day(
    t0_at: datetime, t0_offset_minutes: int, t3_at: datetime
) -> bool:
    local_timezone = timezone(timedelta(minutes=t0_offset_minutes))
    return (
        _as_utc(t3_at).astimezone(local_timezone).date()
        > _as_utc(t0_at).astimezone(local_timezone).date()
    )


def save_delivery_feedback(
    session: Session, learner_id: int, task_id: int, phase: FeedbackPhase, data: FeedbackCreate
) -> DeliveryRead:
    task = authorize_delivery_task(session, learner_id=learner_id, task_id=task_id, write=True)
    occurred_at = _as_utc(data.occurred_at)
    offset = data.occurred_at.utcoffset()
    assert offset is not None
    offset_minutes = int(offset.total_seconds() / 60)
    now = utc_now()
    if occurred_at > now:
        raise HTTPException(status_code=422, detail="反馈发生时间不能晚于提交时间")
    feedback = _latest_feedback(session, task_id)
    previous = feedback.get(phase)
    if (
        previous is not None
        and _as_utc(previous.occurred_at) == occurred_at
        and previous.occurred_offset_minutes == offset_minutes
        and previous.notes == data.notes
    ):
        return _save_delivery(session, learner_id)
    if any(
        (other < phase and _as_utc(row.occurred_at) > occurred_at)
        or (other > phase and _as_utc(row.occurred_at) < occurred_at)
        for other, row in feedback.items()
    ):
        raise HTTPException(status_code=422, detail="反馈发生时间应按 T0 至 T3 的顺序")

    t0 = feedback.get(FeedbackPhase.T0)
    t3 = feedback.get(FeedbackPhase.T3)
    if (
        phase == FeedbackPhase.T3 and t0 is not None
        and not _t3_is_next_day(t0.occurred_at, t0.occurred_offset_minutes, occurred_at)
    ) or (
        phase == FeedbackPhase.T0 and t3 is not None
        and not _t3_is_next_day(occurred_at, offset_minutes, t3.occurred_at)
    ):
        raise HTTPException(status_code=422, detail="T3 反馈的发生日期须晚于 T0")

    task.evidence_revision += 1
    session.add(task)
    session.add(DeliveryFeedback(
        task_id=task_id, phase=phase.value,
        revision=previous.revision + 1 if previous is not None else 1,
        occurred_at=occurred_at, occurred_offset_minutes=offset_minutes,
        submitted_at=now, notes=data.notes,
    ))
    return _save_delivery(session, learner_id)


def review_delivery_task(
    session: Session, coach: User, learner_id: int, task_id: int, data: ReportCreate
) -> DeliveryRead:
    task = authorize_delivery_task(
        session, learner_id=learner_id, task_id=task_id, coach=coach, write=True
    )
    feedback = _latest_feedback(session, task_id)
    requires_complete_feedback = data.decision in (
        ReportDecision.COMPLETED, ReportDecision.PASS, ReportDecision.REGRESS,
    )
    if requires_complete_feedback and set(feedback) != set(FeedbackPhase):
        raise HTTPException(status_code=409, detail="须补齐 T0 至 T3 后才能提交该阶段决定")
    latest = session.exec(
        select(DeliveryReport)
        .where(DeliveryReport.task_id == task_id)
        .order_by(DeliveryReport.version.desc())
    ).first()
    if (
        latest is not None
        and latest.coach_id == coach.id
        and latest.evidence_revision == task.evidence_revision
        and latest.decision == data.decision
        and latest.summary == data.summary
    ):
        return _save_delivery(session, learner_id, coach)
    assert coach.id is not None
    session.add(DeliveryReport(
        task_id=task_id,
        version=latest.version + 1 if latest is not None else 1,
        coach_id=coach.id,
        decision=data.decision.value,
        summary=data.summary,
        evidence_revision=task.evidence_revision,
        feedback_revisions=json.dumps({
            phase.value: feedback[phase].revision for phase in FeedbackPhase if phase in feedback
        }),
    ))
    return _save_delivery(session, learner_id, coach)
