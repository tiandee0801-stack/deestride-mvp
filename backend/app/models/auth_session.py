from sqlmodel import Field, SQLModel


class AuthSession(SQLModel, table=True):
    __tablename__ = "auth_session"

    token_hash: str = Field(primary_key=True, max_length=64)
    user_id: int = Field(foreign_key="user.id", index=True)
    expires_at: int = Field(index=True)
    revoked_at: int | None = None


class CoachApproval(SQLModel, table=True):
    __tablename__ = "coach_approval"

    user_id: int = Field(primary_key=True, foreign_key="user.id")
    approved_at: int
    revoked_at: int | None = None
