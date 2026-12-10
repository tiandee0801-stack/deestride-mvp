from datetime import datetime, timezone
from enum import Enum
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StrictBool, StringConstraints


def _as_utc(value: datetime) -> datetime:
    # SQLite's datetime adapter returns naive values for UTC persisted timestamps.
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


UtcTimestamp = Annotated[datetime, AfterValidator(_as_utc)]


class Camp(str, Enum):
    FOUNDATION = "foundation"
    REBUILD = "rebuild"
    RETURN_TO_SPORT = "return_to_sport"


class CampState(str, Enum):
    LOCKED = "locked"
    AVAILABLE = "available"
    REQUESTED = "requested"
    PASSED = "passed"
    ACTIVE = "active"
    DECLINED = "declined"
    REVOKED = "revoked"


class Decision(str, Enum):
    GRANT = "grant"
    DECLINE = "decline"
    REVOKE = "revoke"


class ScreeningUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    training_clearance: StrictBool
    restrictions: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
    goal: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""


class DecisionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Decision
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    attest_screening: StrictBool = False


class DossierRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    training_clearance: bool | None
    restrictions: str
    goal: str
    submitted_at: UtcTimestamp | None


class CampRead(BaseModel):
    camp: Camp
    state: CampState
    updated_at: UtcTimestamp | None


class CampDecisionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    camp: Camp
    action: str
    actor_id: int
    reason: str
    screening_attested: bool
    created_at: UtcTimestamp


class LearnerCampsRead(BaseModel):
    learner_id: int
    dossier: DossierRead | None
    camps: list[CampRead]
    history: list[CampDecisionRead]
