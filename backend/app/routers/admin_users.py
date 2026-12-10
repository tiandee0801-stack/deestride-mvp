from __future__ import annotations

import re
from secrets import token_urlsafe
from datetime import datetime, timezone
from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlmodel import Session, col, select

from backend.app.core.database import get_session
from backend.app.models.assessment import Assessment
from backend.app.models.checkin import Checkin
from backend.app.models.coach_reply import CoachReply
from backend.app.models.training_log import TrainingLog
from backend.app.models.user import User
from backend.app.schemas.assessment import AssessmentRead
from backend.app.schemas.checkin import CheckinRead
from backend.app.schemas.learner_context import (
    ContextSummaryAssessment,
    ContextSummaryCheckin,
    ContextSummaryCoachReply,
    ContextSummaryStageContent,
    ContextSummaryTrainingLog,
    ContextSummaryUser,
    LearnerContextSummaryResponse,
)
from backend.app.schemas.training_log import TrainingLogRead
from backend.app.schemas.user import (
    AdminResetPasswordResponse,
    CreateTestStudentRequest,
    CreateTestStudentResponse,
    UserAdminListItem,
    UserRead,
)
from backend.app.services.auth_constants import (
    DEFAULT_LEARNER_ROLE,
    is_learner_role,
)
from backend.app.services.learner_context import get_learner_context
from backend.app.services.llm_provider import sanitize_learner_display_text
from backend.app.services.passwords import hash_password
from backend.app.services.username_gen import generate_unique_username, phone_last4
from backend.app.services.user_status import build_user_status

from backend.app.services.access import CoachUser
from backend.app.services.camp_access import (
    assigned_learner_ids, require_coach_learner_access, third_camp_coach_scope,
)

router = APIRouter(tags=["admin-users"])

_STAGE_LABELS: dict[str, str] = {
    "protect": "保护期",
    "recover": "恢复期",
    "strengthen": "强化期",
    "return": "重返期",
}

_EXTRA_MARKER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bfixture\b", re.IGNORECASE),
    re.compile(r"\bmock_marker\b", re.IGNORECASE),
)

_SWELLING_WORSENING = frozenset(
    {"increased", "worse", "worsened", "加重", "恶化", "更明显"}
)
_INSTABILITY_RISK = frozenset(
    {"明显不稳", "踩不住", "踩不住地", "无法负重", "obvious", "severe", "严重不稳"}
)


@router.get("/", response_model=list[UserAdminListItem])
def list_users(
    session: Annotated[Session, Depends(get_session)],
    q: Optional[str] = Query(default=None),
    actor: CoachUser = None,
) -> list[UserAdminListItem]:
    stmt = select(User)
    if actor is not None:
        stmt = stmt.where(col(User.id).in_(assigned_learner_ids(session, actor)))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(User.nickname.like(like), User.phone.like(like)))
    stmt = stmt.order_by(User.id.desc())
    users = list(session.exec(stmt).all())
    items: list[UserAdminListItem] = []
    for user in users:
        status = build_user_status(session, user.id)  # type: ignore[arg-type]
        items.append(
            UserAdminListItem(
                **UserRead.model_validate(user).model_dump(),
                today_checked_in=bool(status["today_checked_in"]),
                consecutive_days=int(status["consecutive_days"]),
                latest_pain_score=status["latest_pain_score"],  # type: ignore[arg-type]
                latest_checkin_date=status["latest_checkin_date"],  # type: ignore[arg-type]
                has_assessment=bool(status["has_assessment"]),
                display_stage=str(status["current_stage"]),
            )
        )
    return items


def _sanitize_coach_display_text(text: Optional[str]) -> Optional[str]:
    if text is None:
        return None
    cleaned = sanitize_learner_display_text(str(text))
    for pattern in _EXTRA_MARKER_PATTERNS:
        cleaned = pattern.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or None


def _format_stage_label(stage: Optional[str]) -> str:
    if not stage:
        return "尚未设置"
    key = stage.strip().lower()
    if key in _STAGE_LABELS:
        return _STAGE_LABELS[key]
    if "保护" in stage:
        return "保护期"
    if "强化" in stage or "力量" in stage:
        return "强化期"
    if "重返" in stage or "回归" in stage or "返场" in stage:
        return "重返期"
    if "恢复" in stage or "基础" in stage:
        return "恢复期"
    return stage


def _latest_row_created_at(
    session: Session,
    model: type,
    user_id: int,
) -> Optional[datetime]:
    row = session.exec(
        select(model)
        .where(model.user_id == user_id)  # type: ignore[attr-defined]
        .order_by(col(model.created_at).desc(), col(model.id).desc())  # type: ignore[attr-defined]
        .limit(1)
    ).first()
    if row is None:
        return None
    return getattr(row, "created_at", None)


def _build_risk_signal_summary(ctx: dict[str, Any]) -> str:
    checkin = ctx.get("latest_checkin") or {}
    assessment = ctx.get("latest_assessment") or {}
    risk_text = str(ctx.get("risk_text_for_rules") or "").strip()

    signals_neuro = any(
        token in risk_text
        for token in ("麻木", "踩不住", "无法负重", "不能踩地", "走不了路", "明显不稳")
    )
    signals_swelling_pain = any(
        token in risk_text
        for token in ("肿胀", "疼痛明显", "疼痛加重", "更疼", "肿得厉害", "越来越肿")
    )

    risk_level = str(checkin.get("risk_level") or "").strip().lower()
    if risk_level in {"high", "emergency"}:
        return "最近打卡标记为较高风险，请优先关注"

    if assessment.get("risk_flag"):
        if signals_neuro:
            return "最近记录出现麻木/踩不住地等风险信号，请优先处理"
        if signals_swelling_pain:
            return "最近记录出现肿胀或疼痛加重倾向，请关注"
        return "最近自测评估标记存在风险信号，请关注"

    if signals_neuro:
        return "最近记录出现麻木/踩不住地等风险信号，请优先处理"
    if signals_swelling_pain:
        return "最近记录出现肿胀或疼痛加重倾向，请关注"

    log = ctx.get("latest_training_log") or {}
    swelling = str(log.get("swelling_change") or "").strip().lower()
    instability = str(log.get("instability_status") or "").strip()
    pain_before = log.get("pain_before")
    pain_after = log.get("pain_after")
    if isinstance(pain_after, int) and pain_after >= 6:
        return "最近记录出现肿胀或疼痛加重倾向，请关注"
    if (
        isinstance(pain_before, int)
        and isinstance(pain_after, int)
        and pain_after - pain_before >= 2
    ):
        return "最近记录出现肿胀或疼痛加重倾向，请关注"
    if swelling in _SWELLING_WORSENING:
        return "最近记录出现肿胀或疼痛加重倾向，请关注"
    if instability in _INSTABILITY_RISK:
        return "最近记录出现麻木/踩不住地等风险信号，请优先处理"

    if risk_text:
        return "最近记录存在需要关注的风险信号，请结合学员反馈判断"

    return "最近记录未见明确高风险信号"


def _build_coach_summary(ctx: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    stage = ctx.get("current_stage")
    training_day = ctx.get("training_day")
    day_num = int(training_day) if isinstance(training_day, int) else 0

    if stage:
        lines.append(f"当前阶段：{_format_stage_label(str(stage))}，第 {day_num} 天")
    else:
        lines.append("当前阶段：尚未设置")

    checkin = ctx.get("latest_checkin") or {}
    if checkin.get("pain_score") is not None:
        lines.append(f"最近打卡疼痛评分：{checkin['pain_score']}")

    log = ctx.get("latest_training_log") or {}
    log_content = _sanitize_coach_display_text(
        str(log.get("content") or "") if log.get("content") else None
    )
    if log_content:
        preview = log_content if len(log_content) <= 80 else log_content[:79].rstrip() + "…"
        lines.append(f"最近训练反馈：{preview}")
    elif log.get("pain_after") is not None:
        lines.append(f"最近训练后疼痛评分：{log['pain_after']}")

    coach = ctx.get("latest_coach_reply") or {}
    coach_content = _sanitize_coach_display_text(
        str(coach.get("content") or "") if coach.get("content") else None
    )
    if coach_content:
        preview = coach_content if len(coach_content) <= 80 else coach_content[:79].rstrip() + "…"
        lines.append(f"最近教练反馈：{preview}")

    if not ctx.get("today_plan_available"):
        lines.append("当前无明确今日计划，需要教练结合实际训练安排判断")

    return lines


def _build_context_summary_response(
    session: Session,
    user: User,
    ctx: dict[str, Any],
) -> LearnerContextSummaryResponse:
    user_id = user.id
    assert user_id is not None

    latest_checkin: Optional[ContextSummaryCheckin] = None
    raw_checkin = ctx.get("latest_checkin")
    if isinstance(raw_checkin, dict):
        latest_checkin = ContextSummaryCheckin(
            pain_score=raw_checkin.get("pain_score"),
            mood=raw_checkin.get("mood"),
            note=_sanitize_coach_display_text(
                str(raw_checkin.get("note") or "") if raw_checkin.get("note") else None
            ),
            risk_level=raw_checkin.get("risk_level"),
            training_day=raw_checkin.get("training_day"),
            checkin_date=raw_checkin.get("checkin_date"),
        )

    latest_training_log: Optional[ContextSummaryTrainingLog] = None
    raw_log = ctx.get("latest_training_log")
    if isinstance(raw_log, dict):
        latest_training_log = ContextSummaryTrainingLog(
            title=str(raw_log.get("title") or ""),
            pain_before=raw_log.get("pain_before"),
            pain_after=raw_log.get("pain_after"),
            swelling_change=raw_log.get("swelling_change"),
            instability_status=raw_log.get("instability_status"),
            completion_status=raw_log.get("completion_status"),
            stage=raw_log.get("stage"),
            content=_sanitize_coach_display_text(
                str(raw_log.get("content") or "") if raw_log.get("content") else None
            ),
            created_at=_latest_row_created_at(session, TrainingLog, user_id),
        )

    latest_assessment: Optional[ContextSummaryAssessment] = None
    raw_assessment = ctx.get("latest_assessment")
    if isinstance(raw_assessment, dict):
        latest_assessment = ContextSummaryAssessment(
            assessment_type=str(raw_assessment.get("assessment_type") or ""),
            score=raw_assessment.get("score"),
            result_summary=_sanitize_coach_display_text(
                str(raw_assessment.get("result_summary") or "")
                if raw_assessment.get("result_summary")
                else None
            ),
            risk_flag=bool(raw_assessment.get("risk_flag")),
            created_at=_latest_row_created_at(session, Assessment, user_id),
        )

    latest_coach_reply: Optional[ContextSummaryCoachReply] = None
    raw_reply = ctx.get("latest_coach_reply")
    if isinstance(raw_reply, dict):
        latest_coach_reply = ContextSummaryCoachReply(
            content=_sanitize_coach_display_text(
                str(raw_reply.get("content") or "") if raw_reply.get("content") else ""
            )
            or "",
            coach_name=str(raw_reply.get("coach_name") or ""),
            related_type=str(raw_reply.get("related_type") or ""),
            created_at=_latest_row_created_at(session, CoachReply, user_id),
        )

    stage_training_content: list[ContextSummaryStageContent] = []
    for item in ctx.get("stage_training_content") or []:
        if not isinstance(item, dict):
            continue
        stage_training_content.append(
            ContextSummaryStageContent(
                title=str(item.get("title") or ""),
                stage=item.get("stage"),
                content=_sanitize_coach_display_text(
                    str(item.get("content") or "") if item.get("content") else None
                ),
            )
        )

    return LearnerContextSummaryResponse(
        user=ContextSummaryUser(
            nickname=user.nickname or "",
            current_stage=ctx.get("current_stage"),
            training_day=int(ctx.get("training_day") or 0),
        ),
        latest_checkin=latest_checkin,
        latest_training_log=latest_training_log,
        latest_assessment=latest_assessment,
        latest_coach_reply=latest_coach_reply,
        stage_training_content=stage_training_content,
        today_plan_available=bool(ctx.get("today_plan_available")),
        today_plan_summary=str(ctx.get("today_plan_summary") or ""),
        missing_fields=list(ctx.get("missing_fields") or []),
        coach_summary=_build_coach_summary(ctx),
        risk_signal_summary=_build_risk_signal_summary(ctx),
    )


def create_test_student(
    body: CreateTestStudentRequest,
    session: Annotated[Session, Depends(get_session)],
) -> CreateTestStudentResponse:
    display_name = (body.display_name or "").strip()
    phone = (body.phone or "").strip()
    if not display_name:
        raise HTTPException(status_code=400, detail="display_name is required")
    if not phone:
        raise HTTPException(status_code=400, detail="phone is required")
    if not phone_last4(phone):
        raise HTTPException(status_code=400, detail="phone must contain at least 4 digits")

    existing_phone = session.exec(select(User).where(User.phone == phone)).first()
    if existing_phone is not None:
        raise HTTPException(status_code=409, detail="phone already registered")

    username = generate_unique_username(
        session, phone=phone, display_name=display_name
    )
    initial_password = token_urlsafe(15)
    user = User(
        nickname=username,
        phone=phone,
        password=hash_password(initial_password),
        role=DEFAULT_LEARNER_ROLE,
        current_stage="待评估",
        training_day=0,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return CreateTestStudentResponse(
        user=UserRead.model_validate(user),
        username=username,
        message=f"已创建学员，用户名 {username}",
        temporary_password=initial_password,
    )


def admin_reset_student_password(
    user_id: int,
    session: Annotated[Session, Depends(get_session)],
) -> AdminResetPasswordResponse:
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    if not is_learner_role(user.role):
        raise HTTPException(
            status_code=400,
            detail="only learner accounts can be reset",
        )

    temporary_password = token_urlsafe(15)
    user.password = hash_password(temporary_password)
    user.updated_at = datetime.now(timezone.utc)
    session.add(user)
    session.commit()
    return AdminResetPasswordResponse(
        user_id=user.id,  # type: ignore[arg-type]
        username=user.nickname or "",
        message="密码已重置",
        temporary_password=temporary_password,
    )


@router.get("/{user_id}/context-summary", response_model=LearnerContextSummaryResponse)
def get_user_context_summary(
    user_id: int,
    session: Annotated[Session, Depends(get_session)],
    actor: CoachUser = None,
) -> LearnerContextSummaryResponse:
    if actor is not None:
        require_coach_learner_access(session, actor, user_id)
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")

    ctx = get_learner_context(session, user_id)
    if not ctx.get("context_available") and "user" in (ctx.get("missing_fields") or []):
        raise HTTPException(status_code=404, detail="user not found")

    latest_reply = ctx.get("latest_coach_reply") or {}
    if actor is not None and latest_reply.get("related_type") == "risk_ticket":
        active, responsible_id = third_camp_coach_scope(session, user_id)
        if active and responsible_id != actor.id:
            ctx["latest_coach_reply"] = None
            ctx["missing_fields"] = [*ctx.get("missing_fields", []), "latest_coach_reply"]

    return _build_context_summary_response(session, user, ctx)


@router.get("/{user_id}")
def get_user_detail(
    user_id: int,
    session: Annotated[Session, Depends(get_session)],
    actor: CoachUser = None,
) -> dict[str, Any]:
    if actor is not None:
        require_coach_learner_access(session, actor, user_id)
    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")

    latest_checkin = session.exec(
        select(Checkin)
        .where(Checkin.user_id == user_id)
        .order_by(Checkin.created_at.desc())
        .limit(1)
    ).first()

    latest_assessment = session.exec(
        select(Assessment)
        .where(Assessment.user_id == user_id)
        .order_by(Assessment.created_at.desc())
        .limit(1)
    ).first()

    latest_training_log = session.exec(
        select(TrainingLog)
        .where(TrainingLog.user_id == user_id)
        .order_by(TrainingLog.created_at.desc())
        .limit(1)
    ).first()

    checkins_count = session.exec(
        select(func.count(Checkin.id)).where(Checkin.user_id == user_id)
    ).one()
    assessments_count = session.exec(
        select(func.count(Assessment.id)).where(Assessment.user_id == user_id)
    ).one()
    training_logs_count = session.exec(
        select(func.count(TrainingLog.id)).where(TrainingLog.user_id == user_id)
    ).one()

    counts = {
        "checkins": int(checkins_count),
        "assessments": int(assessments_count),
        "training_logs": int(training_logs_count),
    }

    return {
        "user": UserRead.model_validate(user).model_dump(),
        "latest_checkin": CheckinRead.model_validate(latest_checkin).model_dump()
        if latest_checkin
        else None,
        "latest_assessment": AssessmentRead.model_validate(latest_assessment).model_dump()
        if latest_assessment
        else None,
        "latest_training_log": TrainingLogRead.model_validate(latest_training_log).model_dump()
        if latest_training_log
        else None,
        "counts": counts,
    }
