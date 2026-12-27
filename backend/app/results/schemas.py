from datetime import date as Day
from enum import StrEnum
from typing import Literal
from uuid import UUID

from app.actions.models import ProposalStatus
from app.calls.schemas import FailedJob, Pause
from app.calls.selection import CallDay, CallOutcome, CallSelection
from app.core.fields import FieldType
from app.core.paging import Page, PageRequest
from app.core.schemas import Schema, UtcDatetime
from app.core.spreadsheets import ChosenRows
from app.evidence.schemas import CheckedValue, Quote
from app.notifications.models import NotificationStatus
from app.themes.schemas import QuestionThemes

# Nothing here holds a contact's name or phone, or a recording, so demo visitors get the same
# models as staff (SECURITY A5). Think of them before adding a field.

SimulatedRespondents = Literal["Simulated respondents"]


class Labelled(Schema):
    """Results never leave the server without saying who answered (PRD 9)."""

    respondents: SimulatedRespondents


class ResultFilter(CallSelection, PageRequest):
    pass


class ResultExport(CallSelection, ChosenRows):
    pass


class ResultValue(CheckedValue):
    question: str
    type: FieldType


class CallResult(Schema):
    id: UUID
    playbook_id: UUID
    playbook: str
    playbook_version: int
    outcome: CallOutcome
    started_at: UtcDatetime | None
    values: list[ResultValue]


class ResultsPage(Page[CallResult], Labelled):
    pass


class SummaryQuery(Schema):
    date: CallDay | None = None
    playbook: UUID | None = None


class SummaryStatus(StrEnum):
    SO_FAR = "so_far"
    FINAL = "final"


class CallCounts(Schema):
    """All but `connected` and `attempted` exclude each other and add up to `attempted`."""

    attempted: int
    connected: int
    completed: int
    ended_early: int
    not_reached: int
    processing: int


class Answer(Schema):
    value_id: UUID
    call_id: UUID
    value: int | float | str
    quotes: list[Quote]


class ChoiceCount(Schema):
    option: str
    count: int
    call_ids: list[UUID]


class Finding(Schema):
    metric: str
    playbook_id: UUID
    playbook: str
    question: str
    type: FieldType
    sample_size: int
    call_ids: list[UUID]
    excluded_count: int
    excluded_call_ids: list[UUID]
    average: float | None
    """Only for numbers, and only from five answers."""
    choices: list[ChoiceCount] | None
    """Only for choices, and only from five answers."""
    answers: list[Answer]
    """The newest five, so all of them when there are fewer."""


class WaitingCall(Schema):
    """A call we could not finish reading. Nothing will try again by itself."""

    call_id: UUID
    started_at: UtcDatetime
    outcome: CallOutcome
    """Still `processing` when its recording or transcript is what failed or waits."""
    failed_job: FailedJob | None
    paused_by: Pause | None
    """At least one of the two is set."""


class WaitingProposal(Schema):
    id: UUID
    call_id: UUID
    started_at: UtcDatetime
    """When the call started, to tell similar items apart."""
    action: str
    status: ProposalStatus


class WaitingValue(Schema):
    id: UUID
    call_id: UUID
    started_at: UtcDatetime
    field_key: str


class WaitingMessage(Schema):
    id: UUID
    call_id: UUID
    started_at: UtcDatetime
    proposal_id: UUID
    template: str
    status: NotificationStatus
    reason: str


class Waiting(Schema):
    calls: list[WaitingCall]
    proposals: list[WaitingProposal]
    values: list[WaitingValue]
    """Without those a proposal is built on: there the proposal is what waits."""
    messages: list[WaitingMessage]


class DailySummary(Labelled):
    date: Day
    status: SummaryStatus
    updated_at: UtcDatetime | None
    """The newest saved change, so a correction made after the day shows its own time."""
    calls: CallCounts
    findings: list[Finding]
    themes: list[QuestionThemes]
    """What came up in open answers. Empty until a model has grouped at least five."""
    waiting: Waiting
