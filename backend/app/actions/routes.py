from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.actions import service
from app.actions.deps import RegistryDep
from app.actions.schemas import (
    OpenProposals,
    PayloadEdit,
    ProposalDetail,
    ProposalFilter,
    ProposalSummary,
    Refusal,
    SeenProposal,
)
from app.core.deps import SessionDep, SettingsDep
from app.core.paging import Page, Slice
from app.identity.access import Staff

router = APIRouter(prefix="/proposals", tags=["proposals"])


@router.get("", response_model=Page[ProposalSummary])
async def list_proposals(
    _: Staff,
    session: SessionDep,
    registry: RegistryDep,
    query: Annotated[ProposalFilter, Query()],
) -> Slice[ProposalSummary]:
    return await service.list_proposals(session, registry, query)


# Before the route below, which would take "open" for an ID.
@router.get("/open")
async def count_open(_: Staff, session: SessionDep) -> OpenProposals:
    return await service.count_open(session)


@router.get("/{proposal_id}")
async def get_proposal(
    proposal_id: UUID, _: Staff, session: SessionDep, registry: RegistryDep
) -> ProposalDetail:
    return await service.get_proposal(session, registry, proposal_id)


@router.put("/{proposal_id}")
async def edit_proposal(
    proposal_id: UUID,
    edit: PayloadEdit,
    staff: Staff,
    session: SessionDep,
    registry: RegistryDep,
) -> ProposalDetail:
    return await service.edit_proposal(session, registry, proposal_id, edit, staff)


@router.post("/{proposal_id}/approve")
async def approve(
    proposal_id: UUID,
    seen: SeenProposal,
    staff: Staff,
    session: SessionDep,
    registry: RegistryDep,
    settings: SettingsDep,
) -> ProposalDetail:
    return await service.approve(
        session, registry, proposal_id, seen, staff, send_messages=settings.whatsapp is not None
    )


@router.post("/{proposal_id}/decline")
async def decline(
    proposal_id: UUID,
    refusal: Refusal,
    staff: Staff,
    session: SessionDep,
    registry: RegistryDep,
) -> ProposalDetail:
    return await service.decline(session, registry, proposal_id, refusal, staff)
