from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.calls.incoming import FinishedCall
from app.calls.outgoing import Outcome
from app.sarvam.agents import InteractionId, SarvamTime

Seconds = Annotated[float, Field(ge=0, le=86_400, allow_inf_nan=False)]


class CallFinished(BaseModel):
    """The parts we use of Sarvam's payload. It may add fields, and we never read the transcript."""

    interaction_id: InteractionId
    user_phone_number: str | None = None
    agent_phone_number: str | None = None
    duration: Seconds = 0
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


class _OurMetadata(BaseModel):
    call_id: UUID
    nonce: Annotated[str, Field(max_length=100)]


class _OurConfig(BaseModel):
    metadata: _OurMetadata


class OutboundProof(BaseModel):
    """What we gave Sarvam with the call. It sends it back."""

    webhook_config: _OurConfig


class OutboundCallFinished(BaseModel):
    """The parts we use of an instant outbound call's payload. We never read the transcript."""

    attempt_id: Annotated[str, Field(min_length=1, max_length=200)]
    status: Literal["connected", "no_answer", "busy", "failed"]
    duration: Seconds | None = None
    interaction_id: InteractionId | None = None

    def outcome(self) -> Outcome | None:
        """None when somebody answered but no conversation is named. The reconciler asks again."""
        if self.status == "connected" and self.interaction_id is None:
            return None
        return Outcome(
            interaction_id=self.interaction_id if self.status == "connected" else None,
            length=timedelta(seconds=self.duration or 0),
            attempt_id=self.attempt_id,
        )
