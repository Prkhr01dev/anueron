from enum import StrEnum
from typing import Annotated
from uuid import UUID

from pydantic import Field, PositiveInt

from app.actions.models import ProposalStatus
from app.calls.conditions import CallNeed, CallStep
from app.calls.models import CallSource, CallState, Direction, Speaker
from app.calls.selection import CallSelection
from app.core.paging import PageRequest
from app.core.schemas import Schema, UtcDatetime
from app.core.search import SearchFilter
from app.core.spreadsheets import ChosenRows
from app.evidence.models import ValueStatus
from app.evidence.schemas import CheckedValue
from app.opt_outs.schemas import CallOptOut


class RunPersonId(Schema):
    run_id: UUID
    contact_id: UUID


class NewBrowserCall(Schema):
    playbook_id: UUID
    version: PositiveInt
    run_person: RunPersonId | None = None
    """Someone in a run whose people are called in the browser. The version is then the run's."""


class BrowserCalls(Schema):
    why_not: str | None
    """Why no call can start now. A person reads it before they choose anything."""


class StartedCall(Schema):
    id: UUID
    base_url: str
    """What the page gives Sarvam's SDK as `baseUrl`."""


class ConnectUrl(Schema):
    """The answer the SDK expects from Sarvam."""

    url: str
    reference_id: UUID


class CallCriteria(CallSelection, SearchFilter):
    state: CallState | None = None
    is_test: bool | None = None
    """Whether one of us talked to a playbook to try it, and it was no part of a launched run."""
    step: CallStep | None = None
    needs: CallNeed | None = None
    value_status: ValueStatus | None = None
    """Calls with at least one value in this state."""
    is_recorded: bool | None = None
    contact: UUID | None = None
    weekday: Annotated[int, Field(ge=1, le=7)] | None = None
    """In India, from 1 for Monday to 7 for Sunday."""
    hour: Annotated[int, Field(ge=0, le=23)] | None = None
    """In India: 9 is from 9:00 until 10:00."""


class CallFilter(CallCriteria, PageRequest):
    pass


class CallExport(CallCriteria, ChosenRows):
    pass


class CallSummary(Schema):
    id: UUID
    contact_name: str
    playbook: str
    direction: Direction
    source: CallSource
    state: CallState
    cost_paise: int | None
    recording_ms: int | None
    manager_answered: bool | None
    """Whether a person took the call when the agent handed it over. Null when it did not."""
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


class Pause(StrEnum):
    """Why the work after a call waits. It goes on by itself once the reason is gone."""

    SPENDING_LIMIT = "spending_limit"
    DAILY_LIMIT = "daily_limit"
    NO_CREDITS = "no_credits"


class CallProposal(Schema):
    id: UUID
    action: str
    status: ProposalStatus


class CallDetail(CallSummary):
    contact_id: UUID | None
    playbook_version: int
    transcript: list[TranscriptLine]
    values: list[CheckedValue]
    proposals: list[CallProposal]
    failed_job: FailedJob | None
    paused_by: Pause | None
    opt_out: CallOptOut | None
    """Set when the contact asked, or seems to have asked, not to be called again."""
