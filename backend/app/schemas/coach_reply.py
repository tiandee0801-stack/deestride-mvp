from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict


def _as_utc(value: datetime) -> datetime:
    # Older database datetime columns do not retain the UTC timezone.
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


UtcTimestamp = Annotated[datetime, AfterValidator(_as_utc)]


class CoachReplyCreate(BaseModel):
    user_id: int
    related_type: str = "general"
    related_id: int = 0
    content: str
    coach_name: str = "教练"


class CoachReplyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    related_type: str
    related_id: int
    content: str
    coach_name: str
    created_at: UtcTimestamp
