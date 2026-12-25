from datetime import UTC, datetime, timedelta
from typing import Annotated

from pydantic import BaseModel, Field

from app.calls.incoming import FinishedCall
from app.sarvam.agents import InteractionId, SarvamTime


class CallFinished(BaseModel):
    """The parts we use of Sarvam's payload. It may add fields, and we never read the transcript."""

    interaction_id: InteractionId
    user_phone_number: str | None = None
    agent_phone_number: str | None = None
    duration: Annotated[float, Field(ge=0, le=86_400, allow_inf_nan=False)] = 0
    start_datetime: SarvamTime | None = None
    end_datetime: SarvamTime | None = None

    def finished(self) -> FinishedCall:
        """Sarvam may leave out either time. The delivery itself comes just after the end."""
        length = timedelta(seconds=self.duration)
        started_at = self.start_datetime or (self.end_datetime or datetime.now(UTC)) - length
        return FinishedCall(
            interaction_id=self.interaction_id,
            dialled=self.agent_phone_number,
            caller=self.user_phone_number,
            started_at=started_at,
            ended_at=self.end_datetime or started_at + length,
        )
