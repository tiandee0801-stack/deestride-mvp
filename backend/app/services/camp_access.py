from fastapi import HTTPException
from sqlalchemy import update
from sqlmodel import Session, select

from backend.app.models.camps import (
    CampDecision,
    CampEnrollment,
    CoachAssignment,
    CoachAssignmentChange,
    LearnerDossier,
    utc_now,
)
from backend.app.models.user import User
from backend.app.schemas.camps import (
    Camp,
    CampRead,
    CampState,
    Decision,
    DecisionCreate,
    LearnerCampsRead,
    ScreeningUpdate,
)
from backend.app.services.auth_constants import COACH_ROLE, LEARNER_ROLES, is_learner_role
from backend.app.services.auth_sessions import is_coach_approved


def learner_account_id(user: User) -> int:
    if user.id is None or not is_learner_role(user.role):
        raise HTTPException(status_code=403, detail="learner account required")
    return user.id


def _coach_account_id(user: User) -> int:
    if user.id is None or user.role != COACH_ROLE:
        raise HTTPException(status_code=403, detail="coach account required")
    return user.id


def _get_learner(session: Session, learner_id: int) -> User:
    learner = session.get(User, learner_id)
    if learner is None or not is_learner_role(learner.role):
        raise HTTPException(status_code=404, detail="learner not found")
    return learner


def _lock_learner(session: Session, learner_id: int) -> None:
    # Serialize same-learner writes on PostgreSQL and SQLite before reading permission state.
    # Lock the existing identity row without changing its data, including on the first application.
    session.exec(
        update(User)
        .where(User.id == learner_id)
        .values(updated_at=User.updated_at)
        .execution_options(synchronize_session=False)
    )
    _get_learner(session, learner_id)


def require_coach_learner_access(
    session: Session, coach: User, learner_id: int
) -> CoachAssignment:
    coach_id = _coach_account_id(coach)
    assignment = session.get(CoachAssignment, (coach_id, learner_id), populate_existing=True)
    if assignment is None or assignment.revoked_at is not None:
        raise HTTPException(status_code=403, detail="coach is not assigned to this learner")
    return assignment


def assigned_learner_ids(session: Session, coach: User) -> list[int]:
    coach_id = _coach_account_id(coach)
    statement = (
        select(CoachAssignment.learner_id)
        .join(User, User.id == CoachAssignment.learner_id)
        .where(
            CoachAssignment.coach_id == coach_id,
            CoachAssignment.revoked_at.is_(None),
            User.role.in_(LEARNER_ROLES),
        )
        .order_by(CoachAssignment.learner_id)
    )
    return list(session.exec(statement).all())


def third_camp_coach_scope(session: Session, learner_id: int) -> tuple[bool, int | None]:
    enrollment = session.get(
        CampEnrollment, (learner_id, Camp.RETURN_TO_SPORT.value), populate_existing=True
    )
    if enrollment is None or enrollment.state != CampState.ACTIVE:
        return False, None
    coach_id = session.exec(
        select(CampDecision.actor_id)
        .where(
            CampDecision.learner_id == learner_id,
            CampDecision.camp == Camp.RETURN_TO_SPORT,
            CampDecision.action == Decision.GRANT,
        )
        .order_by(CampDecision.id.desc())
    ).first()
    if coach_id is None:
        return True, None
    assignment = session.get(CoachAssignment, (coach_id, learner_id), populate_existing=True)
    if assignment is None or assignment.revoked_at is not None or not is_coach_approved(session, coach_id):
        return True, None
    return True, coach_id


def require_service_coach_access(
    session: Session, coach: User, learner_id: int, *, for_update: bool = False
) -> CoachAssignment:
    if for_update:
        _lock_learner(session, learner_id)
    assignment = require_coach_learner_access(session, coach, learner_id)
    active, responsible_id = third_camp_coach_scope(session, learner_id)
    if active and responsible_id != assignment.coach_id:
        raise HTTPException(status_code=403, detail="只有第三营当前负责教练可处理该学员的服务")
    return assignment


def service_coach_learner_ids(session: Session, coach: User) -> list[int]:
    result = []
    for learner_id in assigned_learner_ids(session, coach):
        active, responsible_id = third_camp_coach_scope(session, learner_id)
        if not active or responsible_id == coach.id:
            result.append(learner_id)
    return result


def _record_assignment_change(
    session: Session, assignment: CoachAssignment, action: str, operator: str
) -> None:
    operator = operator.strip()
    if not operator or len(operator) > 100:
        raise ValueError("assignment operator must contain 1–100 characters")
    session.add(
        CoachAssignmentChange(
            coach_id=assignment.coach_id,
            learner_id=assignment.learner_id,
            action=action,
            operator=operator,
        )
    )


def assign_coach(
    session: Session, *, coach_id: int, learner_id: int, operator: str = "local_operator"
) -> CoachAssignment:
    """Provision an existing coach for a learner from a trusted local process."""
    _lock_learner(session, learner_id)
    coach = session.get(User, coach_id)
    if coach is None or coach.role != COACH_ROLE:
        raise HTTPException(status_code=404, detail="coach not found")
    if not is_coach_approved(session, coach_id):
        raise HTTPException(status_code=409, detail="coach approval required before assignment")

    assignment = session.get(CoachAssignment, (coach_id, learner_id))
    if assignment is None:
        assignment = CoachAssignment(coach_id=coach_id, learner_id=learner_id)
    elif assignment.revoked_at is None:
        session.commit()
        return assignment
    else:
        assignment.assigned_at = utc_now()
        assignment.revoked_at = None

    _record_assignment_change(session, assignment, "assign", operator)
    session.add(assignment)
    session.commit()
    session.refresh(assignment)
    return assignment


def revoke_coach_assignment(
    session: Session, *, coach_id: int, learner_id: int, operator: str = "local_operator"
) -> CoachAssignment:
    _lock_learner(session, learner_id)
    assignment = session.get(CoachAssignment, (coach_id, learner_id))
    if assignment is None:
        raise HTTPException(status_code=404, detail="assignment not found")
    if assignment.revoked_at is None:
        assignment.revoked_at = utc_now()
        _record_assignment_change(session, assignment, "revoke", operator)
        session.add(assignment)
    session.commit()
    session.refresh(assignment)
    return assignment


def read_learner_camps(session: Session, learner_id: int) -> LearnerCampsRead:
    dossier = session.get(LearnerDossier, learner_id)
    enrollments = session.exec(
        select(CampEnrollment).where(CampEnrollment.learner_id == learner_id)
    ).all()
    by_camp = {row.camp: row for row in enrollments}
    foundation = by_camp.get(Camp.FOUNDATION)
    base_passed = foundation is not None and foundation.state == CampState.PASSED
    camps = []
    for camp in Camp:
        enrollment = by_camp.get(camp)
        state = enrollment.state if enrollment is not None else CampState.AVAILABLE
        if camp != Camp.FOUNDATION and not base_passed:
            state = CampState.LOCKED
        camps.append(
            CampRead(
                camp=camp,
                state=state,
                updated_at=enrollment.updated_at if enrollment is not None else None,
            )
        )

    history = session.exec(
        select(CampDecision)
        .where(CampDecision.learner_id == learner_id)
        .order_by(CampDecision.id)
    ).all()
    return LearnerCampsRead(learner_id=learner_id, dossier=dossier, camps=camps, history=history)


def _set_camp_state(
    session: Session, learner_id: int, camp: Camp, state: CampState
) -> None:
    enrollment = session.get(CampEnrollment, (learner_id, camp.value))
    if enrollment is None:
        enrollment = CampEnrollment(learner_id=learner_id, camp=camp.value, state=state.value)
    else:
        enrollment.state = state.value
        enrollment.updated_at = utc_now()
    session.add(enrollment)


def _record_camp_action(
    session: Session,
    learner_id: int,
    camp: Camp,
    action: str,
    actor_id: int,
    reason: str = "",
    *,
    screening_attested: bool = False,
) -> None:
    session.add(
        CampDecision(
            learner_id=learner_id,
            camp=camp.value,
            action=action,
            actor_id=actor_id,
            reason=reason,
            screening_attested=screening_attested,
        )
    )


def _commit_camps(session: Session, learner_id: int) -> LearnerCampsRead:
    session.flush()
    result = read_learner_camps(session, learner_id)
    session.commit()
    return result


def _current_state(session: Session, learner_id: int, camp: Camp) -> CampState:
    enrollment = session.get(CampEnrollment, (learner_id, camp.value))
    return CampState(enrollment.state) if enrollment is not None else CampState.AVAILABLE


def _require_foundation_pass(session: Session, learner_id: int) -> None:
    if _current_state(session, learner_id, Camp.FOUNDATION) != CampState.PASSED:
        raise HTTPException(status_code=409, detail="foundation camp must be passed first")


def _revoke_upgrades(session: Session, learner_id: int, actor_id: int) -> None:
    for camp in (Camp.REBUILD, Camp.RETURN_TO_SPORT):
        state = _current_state(session, learner_id, camp)
        if state in (CampState.ACTIVE, CampState.REQUESTED):
            _set_camp_state(session, learner_id, camp, CampState.REVOKED)
            _record_camp_action(session, learner_id, camp, "foundation_revoked", actor_id)


def submit_screening(session: Session, learner: User, data: ScreeningUpdate) -> LearnerCampsRead:
    learner_id = learner_account_id(learner)
    _lock_learner(session, learner_id)
    dossier = session.get(LearnerDossier, learner_id)
    if dossier is None:
        dossier = LearnerDossier(learner_id=learner_id)
    elif all(getattr(dossier, name) == value for name, value in data.model_dump().items()):
        return _commit_camps(session, learner_id)

    dossier.training_clearance = data.training_clearance
    dossier.restrictions = data.restrictions
    dossier.goal = data.goal
    dossier.submitted_at = utc_now()
    session.add(dossier)

    action = "screening_cleared" if data.training_clearance else "screening_not_cleared"
    _record_camp_action(session, learner_id, Camp.FOUNDATION, action, learner_id)
    if not data.training_clearance and _current_state(
        session, learner_id, Camp.FOUNDATION
    ) == CampState.PASSED:
        _set_camp_state(session, learner_id, Camp.FOUNDATION, CampState.REVOKED)
        _record_camp_action(session, learner_id, Camp.FOUNDATION, "screening_withdrawn", learner_id)
        _revoke_upgrades(session, learner_id, learner_id)
    return _commit_camps(session, learner_id)


def apply_for_camp(session: Session, learner: User, camp: Camp) -> LearnerCampsRead:
    if camp == Camp.FOUNDATION:
        raise HTTPException(status_code=409, detail="foundation camp uses screening")
    learner_id = learner_account_id(learner)
    _lock_learner(session, learner_id)
    _require_foundation_pass(session, learner_id)
    state = _current_state(session, learner_id, camp)
    if state not in (CampState.REQUESTED, CampState.ACTIVE):
        _set_camp_state(session, learner_id, camp, CampState.REQUESTED)
        _record_camp_action(session, learner_id, camp, "apply", learner_id)
    return _commit_camps(session, learner_id)


def _decide_foundation(
    session: Session, learner_id: int, state: CampState, data: DecisionCreate
) -> CampState:
    if data.decision == Decision.REVOKE:
        if state != CampState.PASSED:
            raise HTTPException(status_code=409, detail="foundation camp has not passed")
        return CampState.REVOKED
    if data.decision == Decision.DECLINE:
        if state == CampState.PASSED:
            raise HTTPException(status_code=409, detail="revoke a passed foundation decision")
        return CampState.DECLINED

    dossier = session.get(LearnerDossier, learner_id)
    clearance = dossier.training_clearance if dossier is not None else None
    if clearance is False or (clearance is None and not data.attest_screening):
        raise HTTPException(status_code=409, detail="foundation screening is not satisfied")
    return CampState.PASSED


def _decide_upgrade(camp: Camp, state: CampState, decision: Decision) -> CampState:
    if decision == Decision.REVOKE and state == CampState.ACTIVE:
        return CampState.REVOKED
    if decision == Decision.DECLINE and state == CampState.REQUESTED:
        return CampState.DECLINED
    if decision == Decision.GRANT and (camp == Camp.REBUILD or state == CampState.REQUESTED):
        return CampState.ACTIVE
    raise HTTPException(status_code=409, detail="camp decision is not valid for current state")


def decide_camp(
    session: Session, coach: User, learner_id: int, camp: Camp, data: DecisionCreate
) -> LearnerCampsRead:
    _lock_learner(session, learner_id)
    assignment = require_coach_learner_access(session, coach, learner_id)

    if camp != Camp.FOUNDATION:
        _require_foundation_pass(session, learner_id)
    if data.attest_screening and (camp != Camp.FOUNDATION or data.decision != Decision.GRANT):
        raise HTTPException(status_code=422, detail="screening attestation only applies to foundation grant")

    state = _current_state(session, learner_id, camp)
    previously_applied = {
        Decision.GRANT: CampState.PASSED if camp == Camp.FOUNDATION else CampState.ACTIVE,
        Decision.DECLINE: CampState.DECLINED,
        Decision.REVOKE: CampState.REVOKED,
    }
    if state == previously_applied[data.decision]:
        return _commit_camps(session, learner_id)

    if camp == Camp.FOUNDATION:
        new_state = _decide_foundation(session, learner_id, state, data)
    else:
        new_state = _decide_upgrade(camp, state, data.decision)
    _set_camp_state(session, learner_id, camp, new_state)
    _record_camp_action(
        session,
        learner_id,
        camp,
        data.decision.value,
        assignment.coach_id,
        data.reason,
        screening_attested=data.attest_screening,
    )
    if camp == Camp.FOUNDATION and new_state == CampState.REVOKED:
        _revoke_upgrades(session, learner_id, assignment.coach_id)
    return _commit_camps(session, learner_id)
