from collections.abc import Sequence
from uuid import UUID

from fastapi import APIRouter, status

from app.actions.deps import RegistryDep
from app.core.deps import SessionDep
from app.identity.access import Owner, Staff
from app.playbooks import service
from app.playbooks.models import PlaybookVersion
from app.playbooks.repository import Summary
from app.playbooks.schemas import (
    DraftEdit,
    PlaybookDetail,
    PlaybookSummary,
    SeenVersion,
    VersionDetail,
)
from app.playbooks.service import PlaybookHistory
from app.playbooks.spec import PlaybookSpec

router = APIRouter(prefix="/playbooks", tags=["playbooks"])


@router.get("", response_model=list[PlaybookSummary])
async def list_playbooks(_: Staff, session: SessionDep) -> Sequence[Summary]:
    return await service.list_playbooks(session)


@router.get("/{playbook_id}", response_model=PlaybookDetail)
async def get_playbook(playbook_id: UUID, _: Staff, session: SessionDep) -> PlaybookHistory:
    return await service.get_playbook(session, playbook_id)


@router.post("", response_model=PlaybookDetail, status_code=status.HTTP_201_CREATED)
async def create_playbook(
    spec: PlaybookSpec, owner: Owner, session: SessionDep, registry: RegistryDep
) -> PlaybookHistory:
    return await service.create_playbook(session, registry, spec, owner.id)


@router.put("/{playbook_id}/draft", response_model=VersionDetail)
async def save_draft(
    playbook_id: UUID, edit: DraftEdit, owner: Owner, session: SessionDep, registry: RegistryDep
) -> PlaybookVersion:
    return await service.save_draft(session, registry, playbook_id, edit, owner.id)


@router.post("/{playbook_id}/publish", response_model=VersionDetail)
async def publish(
    playbook_id: UUID, seen: SeenVersion, owner: Owner, session: SessionDep, registry: RegistryDep
) -> PlaybookVersion:
    return await service.publish(session, registry, playbook_id, seen, owner.id)
