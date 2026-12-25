from typing import Annotated
from uuid import UUID

from pydantic import PositiveInt, StringConstraints

from app.actions.models import Decision, ProposalStatus
from app.actions.registry import Preview
from app.calls.selection import CallSelection
from app.core.db import JsonObject
from app.core.roles import StaffRole
from app.core.schemas import Schema, UtcDatetime
from app.core.search import SearchRequest
from app.core.text import OneLine
from app.evidence.schemas import CheckedValue
from app.notifications.schemas import NotificationDetail


class SeenProposal(Schema):
    version: PositiveInt


class PayloadEdit(SeenProposal):
    payload: JsonObject


class Refusal(SeenProposal):
    reason: Annotated[OneLine, StringConstraints(max_length=500)]


class ProposalFilter(CallSelection, SearchRequest):
    status: ProposalStatus | None = None
    is_open: bool | None = None
    """Whether it still waits for a decision."""


class OpenProposals(Schema):
    count: int


class ProposalSummary(Schema):
    id: UUID
    call_id: UUID
    action: str
    status: ProposalStatus
    version: int
    approver: StaffRole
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
    values: list[CheckedValue]
    edits: list[EditDetail]
    decision: DecisionDetail | None
    notifications: list[NotificationDetail]
