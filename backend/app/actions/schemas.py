from datetime import date as Day
from typing import Annotated
from uuid import UUID

from pydantic import PositiveInt, StringConstraints

from app.actions.models import Decision, ProposalStatus
from app.actions.registry import Preview
from app.calls.selection import CallDay, CallSelection
from app.core.db import JsonObject
from app.core.paging import PageRequest
from app.core.roles import StaffRole
from app.core.schemas import Schema, UtcDatetime
from app.core.search import SearchFilter
from app.core.text import OneLine
from app.evidence.schemas import CheckedValue
from app.notifications.schemas import NotificationDetail, PlannedMessage


class SeenProposal(Schema):
    version: PositiveInt


class PayloadEdit(SeenProposal):
    payload: JsonObject


class Refusal(SeenProposal):
    reason: Annotated[OneLine, StringConstraints(max_length=500)]


class ProposalCriteria(CallSelection, SearchFilter):
    """`q` finds the contact's name and what is asked for, such as a product or a comment."""

    status: ProposalStatus | None = None
    is_open: bool | None = None
    """Whether it still waits for a decision."""
    is_changed: bool | None = None
    """Whether what was approved differs from what the call led to. Only for approved ones."""
    has_message_problem: bool | None = None
    """Whether one of its messages failed, or may or may not have arrived."""
    decided_from: CallDay | None = None
    decided_to: CallDay | None = None
    """Days in India, both included, on which it was approved or declined."""


class ProposalFilter(ProposalCriteria, PageRequest):
    pass


class RequestDay(Schema):
    """How many requests came on one day in India, by their `created_at`."""

    date: Day
    count: int


class OpenProposals(Schema):
    """`count` is `ready` and `needs_review` together: all that wait for a decision.

    `decided` were approved or declined in the last 7 days, today included. The list shows the
    same ones with `decided_from`, the first of those days in India.
    """

    count: int
    ready: int
    needs_review: int
    decided: int
    decided_from: Day


class ProposalSummary(Schema):
    id: UUID
    call_id: UUID
    action: str
    status: ProposalStatus
    version: int
    approver: StaffRole
    contact_id: UUID | None
    contact_name: str | None
    playbook: str
    call_started_at: UtcDatetime | None
    summary: str | None
    """What is asked, in one line. Absent while the payload is incomplete."""
    created_at: UtcDatetime


class EditDetail(Schema):
    from_version: int
    before: JsonObject
    after: JsonObject
    edited_by: str
    created_at: UtcDatetime


class DecisionDetail(Schema):
    decision: Decision
    proposal_version: int
    decided_by: str
    reason: str | None
    created_at: UtcDatetime


class ProposalDetail(ProposalSummary):
    original_payload: JsonObject
    payload: JsonObject
    warnings: list[str]
    preview: Preview | None
    """What approving would do now. Absent once decided, or while the payload is incomplete."""
    planned_messages: list[PlannedMessage]
    """Whom approving would tell now, by the playbook of that call. Empty once decided."""
    values: list[CheckedValue]
    edits: list[EditDetail]
    decision: DecisionDetail | None
    notifications: list[NotificationDetail]
