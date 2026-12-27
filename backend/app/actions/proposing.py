"""Turning a call's values into something a person can approve. Nothing here approves."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.actions import repository
from app.actions.models import Proposal, ProposalStatus
from app.actions.registry import ActionRegistry
from app.actions.service import checked_input
from app.core.db import JsonObject
from app.core.errors import InvalidInput
from app.core.ids import new_id


async def propose(
    session: AsyncSession,
    registry: ActionRegistry,
    call_id: UUID,
    action: str,
    values: Sequence[object],
    also: JsonObject,
    warnings: Sequence[str],
) -> None:
    """Joins the caller's transaction, which must hold the call's lock.

    `also` holds the parts that the action takes from other questions. `warnings` says what is wrong
    with the values, so none means that every one is verified.
    Asking again only updates the status, and never once a person has edited or decided.
    """
    payload = registry[action].propose(values) | also
    proposal = await repository.lock_proposal_for(session, call_id, action)
    if proposal is None:
        proposal = Proposal(
            id=new_id(), call_id=call_id, action=action, original_payload=payload, payload=payload
        )
        session.add(proposal)
    elif proposal.version > 1 or proposal.payload != payload or _is_decided(proposal):
        return
    if not warnings:
        warnings = await _misfits(session, registry, proposal)
    proposal.warnings = list(warnings)
    proposal.status = ProposalStatus.NEEDS_REVIEW if warnings else ProposalStatus.READY


def _is_decided(proposal: Proposal) -> bool:
    return proposal.status in (ProposalStatus.APPROVED, ProposalStatus.DECLINED)


async def _misfits(
    session: AsyncSession, registry: ActionRegistry, proposal: Proposal
) -> list[str]:
    """Verified values can still make an impossible whole, such as one product on two lines."""
    try:
        with session.no_autoflush:
            await checked_input(session, registry, proposal, proposal.payload)
    except InvalidInput as error:
        return [f"The details do not fit together. {error}"]
    return []
