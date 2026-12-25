from uuid import UUID

from pydantic import PositiveInt

from app.actions.models import ProposalStatus
from app.calls.models import CallSource, CallState, Direction, Speaker
from app.calls.selection import CallSelection
from app.core.schemas import Schema, UtcDatetime
from app.core.search import SearchRequest
from app.evidence.schemas import CheckedValue


class NewBrowserCall(Schema):
    playbook_id: UUID
    version: PositiveInt


class StartedCall(Schema):
    id: UUID
    base_url: str
    """What the page gives Sarvam's SDK as `baseUrl`."""


class ConnectUrl(Schema):
    """The answer the SDK expects from Sarvam."""

    url: str
    reference_id: UUID


class CallFilter(CallSelection, SearchRequest):
    state: CallState | None = None
    direction: Direction | None = None


class CallSummary(Schema):
    id: UUID
    contact_name: str | None
    playbook: str
    direction: Direction
    source: CallSource
    state: CallState
    cost_paise: int | None
    recording_ms: int | None
    started_at: UtcDatetime | None
    ended_at: UtcDatetime | None
    created_at: UtcDatetime


class TranscriptLine(Schema):
    id: UUID
    speaker: Speaker
    text: str
    start_ms: int
    end_ms: int


class FailedJob(Schema):
    kind: str
    error: str


class CallProposal(Schema):
    id: UUID
    action: str
    status: ProposalStatus


class CallDetail(CallSummary):
    playbook_version: int
    transcript: list[TranscriptLine]
    values: list[CheckedValue]
    proposals: list[CallProposal]
    failed_job: FailedJob | None
