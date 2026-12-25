from typing import Annotated
from uuid import UUID

from pydantic import PositiveInt, StringConstraints

from app.actions.models import Decision, ProposalStatus
from app.actions.registry import Preview
from app.core.db import JsonObject
from app.core.paging import PageRequest
from app.core.roles import StaffRole
from app.core.schemas import Schema, UtcDatetime
from app.core.text import OneLine
from app.evidence.schemas import CheckedValue
from app.notifications.schemas import NotificationDetail


class SeenProposal(Schema):
    version: PositiveInt


class PayloadEdit(SeenProposal):
    payload: JsonObject


class Refusal(SeenProposal):
    reason: Annotated[OneLine, StringConstraints(max_length=500)]


class ProposalFilter(PageRequest):
    status: ProposalStatus | None = None


class ProposalSummary(Schema):
    id: UUID
    call_id: UUID
    action: str
    status: ProposalStatus
    version: int
    contact_name: str | None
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
    approver: StaffRole
    original_payload: JsonObject
    payload: JsonObject
    warnings: list[str]
    preview: Preview | None
    """What approving would do now. Absent once decided, or while the payload is incomplete."""
    values: list[CheckedValue]
    edits: list[EditDetail]
    decision: DecisionDetail | None
    notifications: list[NotificationDetail]
