"""Reviewing proposals. Nothing here knows what an action does; the registry supplies that."""

from collections import defaultdict
from collections.abc import Sequence
from contextlib import suppress
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions import repository
from app.actions.models import Approval, Decision, Proposal, ProposalEdit, ProposalStatus
from app.actions.registry import ActionRegistry, Preview
from app.actions.schemas import (
    DecisionDetail,
    EditDetail,
    OpenProposals,
    PayloadEdit,
    ProposalCriteria,
    ProposalDetail,
    ProposalFilter,
    ProposalSummary,
    Refusal,
    RequestDay,
    SeenProposal,
)
from app.audit.service import record
from app.calls.models import Call
from app.calls.repository import contact_name as contact_name_of
from app.core.errors import (
    Conflict,
    Forbidden,
    InvalidInput,
    StaleVersion,
    describe_validation,
    found,
)
from app.core.ids import new_id
from app.core.paging import Slice
from app.core.quotas import require_room
from app.core.roles import Role, StaffRole
from app.core.schemas import IST, Schema
from app.core.transactions import add_first
from app.evidence.repository import captured_values
from app.identity.schemas import CurrentUser
from app.notifications.repository import by_proposal
from app.notifications.schemas import PlannedMessage
from app.notifications.service import announce, foresee
from app.playbooks.spec import PlaybookSpec

_RECENT_DAYS = 7


async def list_proposals(
    session: AsyncSession, registry: ActionRegistry, query: ProposalFilter
) -> Slice[ProposalSummary]:
    page = await repository.proposals(session, registry, query)
    asked = await _describe(session, registry, [row.Proposal for row in page.items])
    items = [
        _summary(row.Proposal, row.Call, row.contact_name, asked.get(row.id)) for row in page.items
    ]
    return Slice(items, page.next_before)


async def list_days(
    session: AsyncSession, registry: ActionRegistry, query: ProposalCriteria
) -> list[RequestDay]:
    return [RequestDay(**row._mapping) for row in await repository.days(session, registry, query)]


async def _describe(
    session: AsyncSession, registry: ActionRegistry, proposals: Sequence[Proposal]
) -> dict[UUID, str | None]:
    """What each one asks for. Those with an incomplete payload are left out."""
    by_action: defaultdict[str, dict[UUID, Schema]] = defaultdict(dict)
    for proposal in proposals:
        with suppress(InvalidInput):
            by_action[proposal.action][proposal.id] = _input(
                registry, proposal.action, proposal.payload
            )
    asked: dict[UUID, str | None] = {}
    for action, inputs in by_action.items():
        texts = await registry[action].describe(session, list(inputs.values()))
        asked |= zip(inputs, texts, strict=True)
    return asked


def _summary(
    proposal: Proposal, call: Call, contact_name: str, asked: str | None
) -> ProposalSummary:
    return ProposalSummary(
        id=proposal.id,
        call_id=proposal.call_id,
        action=proposal.action,
        status=proposal.status,
        version=proposal.version,
        approver=_approver(proposal, call),
        contact_id=call.contact_id,
        contact_name=contact_name,
        playbook=str(call.playbook_spec.get("name", "")),
        call_started_at=call.started_at,
        summary=asked,
        created_at=proposal.created_at,
    )


async def count_open(session: AsyncSession) -> OpenProposals:
    decided_from = datetime.now(IST).date() - timedelta(days=_RECENT_DAYS - 1)
    counts = await repository.counts(session, decided_from)
    return OpenProposals(**counts._mapping, decided_from=decided_from)


async def get_proposal(
    session: AsyncSession, registry: ActionRegistry, proposal_id: UUID, *, send_messages: bool
) -> ProposalDetail:
    proposal = found(await repository.proposal(session, proposal_id), "Proposal")
    call = await repository.call_of(session, proposal)
    decision = await repository.decision(session, proposal_id)
    contact_name = await contact_name_of(session, call)
    asked = await _describe(session, registry, [proposal])
    summary = _summary(proposal, call, contact_name, asked.get(proposal_id))
    planned: list[PlannedMessage] = []
    if not decision:
        event = registry[proposal.action].emits
        planned = await foresee(session, call, event, summary.summary, live=send_messages)
    return ProposalDetail(
        **dict(summary),
        original_payload=proposal.original_payload,
        payload=proposal.payload,
        warnings=proposal.warnings,
        preview=None if decision else await _current_preview(session, registry, proposal),
        planned_messages=planned,
        values=await captured_values(session, proposal.call_id),
        edits=[
            EditDetail.model_validate(edit, from_attributes=True)
            for edit in await repository.edits(session, proposal_id)
        ],
        decision=DecisionDetail.model_validate(decision, from_attributes=True)
        if decision
        else None,
        notifications=(await by_proposal(session, [proposal_id])).get(proposal_id, []),
    )


async def edit_proposal(
    session: AsyncSession,
    registry: ActionRegistry,
    proposal_id: UUID,
    edit: PayloadEdit,
    staff: CurrentUser,
    *,
    send_messages: bool,
) -> ProposalDetail:
    """A complete, valid payload from a person settles whatever needed review."""
    async with session.begin():
        proposal = await _lock_seen(session, proposal_id, edit)
        if proposal.status in (ProposalStatus.APPROVED, ProposalStatus.DECLINED):
            raise Conflict("This was already decided, so it can no longer be edited.")
        data = await checked_input(session, registry, proposal, edit.payload)
        if preview := registry[proposal.action].preview:
            await preview(session, proposal, data)
        after = data.model_dump(mode="json", exclude_none=True)
        await require_room(session, ProposalEdit)
        session.add(
            ProposalEdit(
                proposal_id=proposal.id,
                from_version=proposal.version,
                before=proposal.payload,
                after=after,
                edited_by=staff.id,
            )
        )
        proposal.payload = after
        proposal.version += 1
        proposal.status = ProposalStatus.READY
        record(session, staff.id, "proposal.edited", proposal.id, version=proposal.version)
    return await get_proposal(session, registry, proposal_id, send_messages=send_messages)


async def approve(
    session: AsyncSession,
    registry: ActionRegistry,
    proposal_id: UUID,
    seen: SeenProposal,
    staff: CurrentUser,
    *,
    send_messages: bool,
) -> ProposalDetail:
    """Without `send_messages`, the messages that this announces are only previews."""
    async with session.begin():
        proposal = await _lock_seen(session, proposal_id, seen)
        await _require_approver(session, proposal, staff)
        if proposal.status is ProposalStatus.NEEDS_REVIEW:
            raise Conflict(
                "This cannot be approved yet, because some details are unclear."
                " Correct or remove them first."
            )
        if not _already(proposal, Decision.APPROVED):
            data = await checked_input(session, registry, proposal, proposal.payload)
            approval_id = await _decide(session, proposal, Decision.APPROVED, staff)
            action = registry[proposal.action]
            if action.execute:
                await action.execute(session, approval_id, data)
            [text] = await action.describe(session, [data])
            await announce(
                session,
                await repository.call_of(session, proposal),
                approval_id,
                action.emits,
                found(text, "Product"),
                live=send_messages,
            )
    return await get_proposal(session, registry, proposal_id, send_messages=send_messages)


async def decline(
    session: AsyncSession,
    registry: ActionRegistry,
    proposal_id: UUID,
    refusal: Refusal,
    staff: CurrentUser,
    *,
    send_messages: bool,
) -> ProposalDetail:
    async with session.begin():
        proposal = await _lock_seen(session, proposal_id, refusal)
        await _require_approver(session, proposal, staff)
        if not _already(proposal, Decision.DECLINED):
            await _decide(session, proposal, Decision.DECLINED, staff, refusal.reason)
    return await get_proposal(session, registry, proposal_id, send_messages=send_messages)


async def _lock_seen(session: AsyncSession, proposal_id: UUID, seen: SeenProposal) -> Proposal:
    proposal = found(await repository.lock_proposal(session, proposal_id), "Proposal")
    if proposal.version != seen.version:
        raise StaleVersion
    return proposal


def _approver(proposal: Proposal, call: Call) -> StaffRole:
    """From the playbook as it was during the call, not as it is now."""
    # Read without the full model, so a spec in an older format can still be shown and declined.
    rules: Any = call.playbook_spec.get("actions", [])
    approvers = (rule["approve"] for rule in rules if rule["use"] == proposal.action)
    # A proposal its playbook does not mention should not exist, so only the owner may decide it.
    return StaffRole(next(approvers, StaffRole.OWNER))


async def _require_approver(session: AsyncSession, proposal: Proposal, staff: CurrentUser) -> None:
    call = await repository.call_of(session, proposal)
    if staff.role is not Role.OWNER and _approver(proposal, call) is StaffRole.OWNER:
        raise Forbidden("Only an owner can decide this.")


def _already(proposal: Proposal, wanted: Decision) -> bool:
    """True when a repeated click asks for what was already done."""
    if proposal.status is ProposalStatus(wanted):
        return True
    if proposal.status in (ProposalStatus.APPROVED, ProposalStatus.DECLINED):
        raise Conflict(f"This was already {proposal.status}, so nothing was changed now.")
    return False


async def _decide(
    session: AsyncSession,
    proposal: Proposal,
    decision: Decision,
    staff: CurrentUser,
    reason: str | None = None,
) -> UUID:
    proposal.status = ProposalStatus(decision)
    # The approval's foreign key points at the status it decided, so that must be saved first.
    await session.flush()
    approval = Approval(
        id=new_id(),
        proposal_id=proposal.id,
        proposal_version=proposal.version,
        decision=decision,
        decided_by=staff.id,
        original_payload=proposal.original_payload,
        final_payload=proposal.payload if decision is Decision.APPROVED else None,
        reason=reason,
    )
    await add_first(session, approval)
    record(session, staff.id, f"proposal.{decision}", proposal.id, version=proposal.version)
    return approval.id


def _input(registry: ActionRegistry, action: str, payload: dict[str, object]) -> Schema:
    try:
        data: Schema = registry[action].input.model_validate(payload)
    except ValidationError as error:
        raise InvalidInput(describe_validation(error.errors())) from None
    return data


async def checked_input(
    session: AsyncSession, registry: ActionRegistry, proposal: Proposal, payload: dict[str, object]
) -> Schema:
    """The payload, once it also fits the limits its playbook sets for that field."""
    data = _input(registry, proposal.action, payload)
    call = await repository.call_of(session, proposal)
    try:
        field = PlaybookSpec.model_validate(call.playbook_spec).source_of(proposal.action)
    except ValidationError:
        field = None
    if field is None:
        raise Conflict("This call's playbook does not allow this action. Decline it instead.")
    called_on = (call.started_at or call.created_at).astimezone(IST).date()
    field.check(registry[proposal.action].value(data), called_on)
    return data


async def _current_preview(
    session: AsyncSession, registry: ActionRegistry, proposal: Proposal
) -> Preview | None:
    preview = registry[proposal.action].preview
    if preview is None:
        return None
    try:
        return await preview(session, proposal, _input(registry, proposal.action, proposal.payload))
    except InvalidInput:
        return None
