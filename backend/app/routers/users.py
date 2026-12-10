from datetime import datetime, timezone
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlmodel import Session, or_, select

from backend.app.core.database import get_session
from backend.app.models.user import User
from backend.app.schemas.auth import (
    AuthResponse,
    PasswordResetResponse,
    UserLogin,
    UserRegister,
    UserResetPassword,
)
from backend.app.schemas.user import UserRead, UserStatusResponse, UserUpdate
from backend.app.services.auth_constants import (
    COACH_ROLE,
    is_learner_role,
    normalize_register_role,
)
from backend.app.services.auth_sessions import (
    clear_session_cookie,
    get_current_user,
    is_coach_approved,
    issue_session,
    read_session_token,
    revoke_session,
    revoke_user_sessions,
    set_session_cookie,
    validate_browser_origin,
)
from backend.app.services.passwords import hash_password, looks_hashed, verify_password
from backend.app.services.user_status import build_user_status

router = APIRouter(tags=["users"])
DatabaseSession = Annotated[Session, Depends(get_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_nickname(value: str) -> str:
    return value.strip()


def _normalize_phone(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _auth_response(session: Session, user: User) -> AuthResponse:
    session.flush()
    assert user.id is not None
    token = issue_session(session, user.id)
    session.commit()
    session.refresh(user)
    return AuthResponse(user=UserRead.model_validate(user), token=token)


def register_user(session: Session, body: UserRegister) -> AuthResponse:
    nickname = _normalize_nickname(body.nickname)
    if not nickname:
        raise HTTPException(status_code=400, detail="nickname is required")
    if body.role.strip().lower() == COACH_ROLE:
        raise HTTPException(status_code=403, detail="coach accounts require provisioning")

    phone = _normalize_phone(body.phone)

    filters = [User.nickname == nickname]
    if phone:
        filters.append(User.phone == phone)
    existing = session.exec(select(User).where(or_(*filters))).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail="user already exists")

    user = User(
        nickname=nickname,
        phone=phone,
        password=hash_password(body.password),
        role=normalize_register_role(body.role),
        current_stage="待评估",
        training_day=0,
    )
    session.add(user)
    return _auth_response(session, user)


def login_user(session: Session, body: UserLogin) -> AuthResponse:
    nickname = _normalize_nickname(body.nickname) if body.nickname else None
    phone = _normalize_phone(body.phone)
    if not nickname and not phone:
        raise HTTPException(status_code=400, detail="nickname or phone is required")

    stmt = select(User)
    if nickname:
        stmt = stmt.where(User.nickname == nickname)
    if phone:
        stmt = stmt.where(User.phone == phone)

    matches = session.exec(stmt.limit(2).with_for_update()).all()
    user = matches[0] if len(matches) == 1 else None
    if user is None or not verify_password(body.password, user.password):
        raise HTTPException(status_code=401, detail="invalid credentials")
    if user.role == COACH_ROLE and not is_coach_approved(session, user.id):
        raise HTTPException(status_code=403, detail="coach access requires approval")
    if body.expected_role == "coach" and user.role != COACH_ROLE:
        raise HTTPException(status_code=403, detail="coach access required")
    if body.expected_role == "student" and not is_learner_role(user.role):
        raise HTTPException(status_code=403, detail="student access required")
    if not looks_hashed(user.password):
        user.password = hash_password(body.password)
        user.updated_at = _utc_now()
        session.add(user)
    return _auth_response(session, user)


def _deliver_session(response: Response, auth: AuthResponse, transport: str) -> AuthResponse:
    response.headers["Cache-Control"] = "no-store"
    if transport == "bearer":
        return auth
    assert auth.token is not None
    set_session_cookie(response, auth.token)
    return AuthResponse(user=auth.user)


@router.post("/register", response_model=AuthResponse)
def register(
    session: DatabaseSession,
    body: UserRegister,
    request: Request,
    response: Response,
) -> AuthResponse:
    validate_browser_origin(request)
    return _deliver_session(response, register_user(session, body), body.session_transport)


@router.post("/login", response_model=AuthResponse)
def login(
    session: DatabaseSession,
    body: UserLogin,
    request: Request,
    response: Response,
) -> AuthResponse:
    validate_browser_origin(request)
    return _deliver_session(response, login_user(session, body), body.session_transport)


@router.post("/logout", status_code=204)
def logout(session: DatabaseSession, request: Request, response: Response) -> None:
    if request.cookies:
        validate_browser_origin(request)
    revoke_session(session, read_session_token(request))
    session.commit()
    clear_session_cookie(response)


@router.post("/reset-password", response_model=PasswordResetResponse)
def reset_password(
    session: DatabaseSession,
    body: UserResetPassword,
    current_user: CurrentUser,
    response: Response,
) -> PasswordResetResponse:
    if body.new_password != body.confirm_password:
        raise HTTPException(status_code=400, detail="passwords do not match")

    user = session.exec(
        select(User)
        .where(User.id == current_user.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    if not verify_password(body.current_password, user.password):
        raise HTTPException(status_code=403, detail="invalid current password")

    assert user.id is not None
    user.password = hash_password(body.new_password)
    user.updated_at = _utc_now()
    session.add(user)
    revoke_user_sessions(session, user.id)
    session.commit()
    clear_session_cookie(response)
    return PasswordResetResponse(message="password changed")


def get_user_status(session: Session, user_id: int) -> UserStatusResponse:
    try:
        payload = build_user_status(session, user_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="user not found") from exc
    return UserStatusResponse.model_validate(payload)


@router.get("/status", response_model=UserStatusResponse)
def get_my_status(session: DatabaseSession, current_user: CurrentUser) -> UserStatusResponse:
    assert current_user.id is not None
    return get_user_status(session, current_user.id)


@router.get("/me", response_model=UserRead)
def get_me(current_user: CurrentUser) -> User:
    return current_user


@router.put("/me", response_model=UserRead)
def update_me(
    session: DatabaseSession,
    body: UserUpdate,
    current_user: CurrentUser,
) -> User:
    updates = body.model_dump(exclude_unset=True)
    filters = []
    if "nickname" in updates:
        nickname = _normalize_nickname(updates["nickname"] or "")
        if not nickname or len(nickname) > 64:
            raise HTTPException(status_code=400, detail="invalid nickname")
        updates["nickname"] = nickname
        filters.append(User.nickname == nickname)
    if "phone" in updates:
        phone = _normalize_phone(updates["phone"])
        if phone and len(phone) > 32:
            raise HTTPException(status_code=400, detail="invalid phone")
        updates["phone"] = phone
        if phone:
            filters.append(User.phone == phone)
    if filters and session.exec(
        select(User).where(User.id != current_user.id, or_(*filters))
    ).first() is not None:
        raise HTTPException(status_code=409, detail="user already exists")

    for key, value in updates.items():
        setattr(current_user, key, value)
    current_user.updated_at = _utc_now()
    session.add(current_user)
    session.commit()
    session.refresh(current_user)
    return current_user
