from hashlib import sha256
from secrets import token_urlsafe
from time import time
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.exc import OperationalError, ProgrammingError
from sqlmodel import Session, select

from backend.app.core.config import get_settings
from backend.app.core.database import get_session
from backend.app.models.auth_session import AuthSession, CoachApproval
from backend.app.models.user import User
from backend.app.services.auth_constants import COACH_ROLE

SESSION_COOKIE = "deestride_session"
SESSION_SECONDS = 60 * 60 * 24
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _token_hash(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()


def _raise_if_schema_missing(error: OperationalError | ProgrammingError) -> None:
    if getattr(error.orig, "pgcode", None) == "42P01" or "no such table" in str(error.orig):
        raise HTTPException(status_code=503, detail="account service unavailable") from error


def issue_session(session: Session, user_id: int) -> str:
    token = token_urlsafe(32)
    session.add(
        AuthSession(
            token_hash=_token_hash(token),
            user_id=user_id,
            expires_at=int(time()) + SESSION_SECONDS,
        )
    )
    try:
        session.flush()
    except (OperationalError, ProgrammingError) as error:
        _raise_if_schema_missing(error)
        raise
    return token


def _cookie_is_secure() -> bool:
    return get_settings().APP_ENV.strip().lower() not in {"development", "local", "test"}


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_SECONDS,
        path="/api",
        secure=_cookie_is_secure(),
        httponly=True,
        samesite="lax",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        SESSION_COOKIE,
        path="/api",
        secure=_cookie_is_secure(),
        httponly=True,
        samesite="lax",
    )


def validate_browser_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    allowed = {str(request.base_url).rstrip("/"), *get_settings().cors_origin_list}
    if origin is not None and origin not in allowed:
        raise HTTPException(status_code=403, detail="untrusted browser origin")
    if origin is None and request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(status_code=403, detail="untrusted browser origin")


def read_session_token(request: Request) -> str | None:
    authorization = request.headers.get("authorization")
    if authorization is not None:
        scheme, _, token = authorization.partition(" ")
        if scheme.lower() == "bearer" and token:
            return token
        return None

    token = request.cookies.get(SESSION_COOKIE)
    if token and request.method not in SAFE_METHODS:
        validate_browser_origin(request)
    return token


def _active_session(session: Session, token: str | None) -> AuthSession | None:
    if not token or len(token) > 128:
        return None
    try:
        item = session.get(AuthSession, _token_hash(token))
    except (OperationalError, ProgrammingError) as error:
        _raise_if_schema_missing(error)
        raise
    if item is None or item.revoked_at is not None or item.expires_at <= int(time()):
        return None
    return item


def is_coach_approved(session: Session, user_id: int | None) -> bool:
    if user_id is None:
        return False
    try:
        item = session.get(CoachApproval, user_id)
    except (OperationalError, ProgrammingError) as error:
        _raise_if_schema_missing(error)
        raise
    return item is not None and item.revoked_at is None


def revoke_session(session: Session, token: str | None) -> None:
    item = _active_session(session, token)
    if item is not None:
        item.revoked_at = int(time())
        session.add(item)


def revoke_user_sessions(session: Session, user_id: int) -> None:
    now = int(time())
    sessions = session.exec(
        select(AuthSession).where(
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
    )
    for item in sessions:
        item.revoked_at = now
        session.add(item)


def get_current_user(
    request: Request, session: Annotated[Session, Depends(get_session)]
) -> User:
    item = _active_session(session, read_session_token(request))
    user = session.get(User, item.user_id) if item is not None else None
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if user.role == COACH_ROLE and not is_coach_approved(session, user.id):
        raise HTTPException(status_code=403, detail="coach access requires approval")
    return user


def require_coach(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    if current_user.role != COACH_ROLE:
        raise HTTPException(status_code=403, detail="coach access required")
    return current_user
