from typing import Literal, Optional

from pydantic import BaseModel, Field

from backend.app.schemas.user import UserRead


class UserRegister(BaseModel):
    nickname: str = Field(min_length=1, max_length=64)
    phone: Optional[str] = Field(default=None, max_length=32)
    password: str = Field(min_length=6, max_length=128)
    role: str = Field(default="student")
    session_transport: Literal["cookie", "bearer"] = "cookie"


class UserLogin(BaseModel):
    nickname: Optional[str] = Field(default=None, max_length=64)
    phone: Optional[str] = Field(default=None, max_length=32)
    password: str = Field(min_length=1, max_length=128)
    session_transport: Literal["cookie", "bearer"] = "cookie"
    expected_role: Literal["student", "coach"] | None = None


class UserResetPassword(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=6, max_length=128)
    confirm_password: str = Field(min_length=1, max_length=128)


class PasswordResetResponse(BaseModel):
    message: str


class AuthResponse(BaseModel):
    user: UserRead
    token: str | None = None
