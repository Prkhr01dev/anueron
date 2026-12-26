from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.actions import service
from app.actions.deps import RegistryDep
from app.actions.schemas import (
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
from app.core.deps import SessionDep, SettingsDep
from app.core.paging import Page, Slice
from app.identity.access import Staff

router = APIRouter(prefix="/proposals", tags=["proposals"])


def _sends_messages(settings: SettingsDep) -> bool:
    return settings.whatsapp is not None


SendsMessages = Annotated[bool, Depends(_sends_messages)]


@router.get("", response_model=Page[ProposalSummary])
async def list_proposals(
    _: Staff,
    session: SessionDep,
    registry: RegistryDep,
    query: Annotated[ProposalFilter, Query()],
) -> Slice[ProposalSummary]:
    return await service.list_proposals(session, registry, query)


# This one and the next come before `/{proposal_id}`, which would take their names for an ID.
@router.get("/open")
async def count_open(_: Staff, session: SessionDep) -> OpenProposals:
    return await service.count_open(session)


@router.get("/days")
async def list_days(
    _: Staff,
    session: SessionDep,
    registry: RegistryDep,
    query: Annotated[ProposalCriteria, Query()],
) -> list[RequestDay]:
    """The day headings of the whole list with these filters, not only of the pages read so far."""
    return await service.list_days(session, registry, query)


@router.get("/{proposal_id}")
async def get_proposal(
    proposal_id: UUID,
    _: Staff,
    session: SessionDep,
    registry: RegistryDep,
    sends_messages: SendsMessages,
) -> ProposalDetail:
    return await service.get_proposal(session, registry, proposal_id, send_messages=sends_messages)


@router.put("/{proposal_id}")
async def edit_proposal(
    proposal_id: UUID,
    edit: PayloadEdit,
    staff: Staff,
    session: SessionDep,
    registry: RegistryDep,
    sends_messages: SendsMessages,
) -> ProposalDetail:
    return await service.edit_proposal(
        session, registry, proposal_id, edit, staff, send_messages=sends_messages
    )


@router.post("/{proposal_id}/approve")
async def approve(
    proposal_id: UUID,
    seen: SeenProposal,
    staff: Staff,
    session: SessionDep,
    registry: RegistryDep,
    sends_messages: SendsMessages,
) -> ProposalDetail:
    return await service.approve(
        session, registry, proposal_id, seen, staff, send_messages=sends_messages
    )


@router.post("/{proposal_id}/decline")
async def decline(
    proposal_id: UUID,
    refusal: Refusal,
    staff: Staff,
    session: SessionDep,
    registry: RegistryDep,
    sends_messages: SendsMessages,
) -> ProposalDetail:
    return await service.decline(
        session, registry, proposal_id, refusal, staff, send_messages=sends_messages
    )
