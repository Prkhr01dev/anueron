from datetime import UTC, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from pydantic import AfterValidator, BaseModel, ConfigDict

# What "today" means to the people on these calls.
IST = ZoneInfo("Asia/Kolkata")

# PostgreSQL returns times in the server's own zone; responses are always UTC.
UtcDatetime = Annotated[datetime, AfterValidator(lambda value: value.astimezone(UTC))]


class Schema(BaseModel):
    """Base of every request, response and playbook model: unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid", frozen=True)
