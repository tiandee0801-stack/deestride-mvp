from datetime import datetime, timezone

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class LearnerDossier(SQLModel, table=True):
    __tablename__ = "learner_dossier"

    learner_id: int = Field(primary_key=True, foreign_key="user.id")
    training_clearance: bool | None = None
    restrictions: str = Field(default="", max_length=1000)
    goal: str = Field(default="", max_length=500)
    submitted_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class CoachAssignment(SQLModel, table=True):
    __tablename__ = "coach_assignment"

    coach_id: int = Field(primary_key=True, foreign_key="user.id")
    learner_id: int = Field(primary_key=True, foreign_key="user.id", index=True)
    assigned_at: datetime = Field(default_factory=utc_now, sa_type=DateTime(timezone=True))
    revoked_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class CoachAssignmentChange(SQLModel, table=True):
    __tablename__ = "coach_assignment_change"

    id: int | None = Field(default=None, primary_key=True)
    coach_id: int = Field(foreign_key="user.id")
    learner_id: int = Field(foreign_key="user.id", index=True)
    action: str = Field(max_length=16)
    operator: str = Field(max_length=100)
    created_at: datetime = Field(default_factory=utc_now, sa_type=DateTime(timezone=True))


class CampEnrollment(SQLModel, table=True):
    __tablename__ = "camp_enrollment"

    learner_id: int = Field(primary_key=True, foreign_key="user.id")
    camp: str = Field(primary_key=True, max_length=32)
    state: str = Field(max_length=16)
    updated_at: datetime = Field(default_factory=utc_now, sa_type=DateTime(timezone=True))


class CampDecision(SQLModel, table=True):
    __tablename__ = "camp_decision"

    id: int | None = Field(default=None, primary_key=True)
    learner_id: int = Field(foreign_key="user.id", index=True)
    camp: str = Field(max_length=32)
    action: str = Field(max_length=32)
    actor_id: int = Field(foreign_key="user.id")
    reason: str = Field(default="", max_length=1000)
    screening_attested: bool = False
    created_at: datetime = Field(default_factory=utc_now, sa_type=DateTime(timezone=True))
