from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.actions.deps import RegistryDep
from app.core.deps import SessionDep, SettingsDep
from app.identity.access import Owner
from app.privacy.erasure import Eraser
from app.privacy.schemas import ErasurePreview, SeenErasure

router = APIRouter(prefix="/contacts/{contact_id}/erasure", tags=["privacy"])


def eraser(registry: RegistryDep, settings: SettingsDep) -> Eraser:
    return Eraser(registry, settings.data_dir)


EraserDep = Annotated[Eraser, Depends(eraser)]


@router.get("")
async def preview_erasure(
    contact_id: UUID, _: Owner, session: SessionDep, eraser: EraserDep
) -> ErasurePreview:
    return await eraser.preview(session, contact_id)


@router.post("", status_code=status.HTTP_204_NO_CONTENT)
async def erase_contact(
    contact_id: UUID, seen: SeenErasure, owner: Owner, session: SessionDep, eraser: EraserDep
) -> None:
    await eraser.erase_contact(session, contact_id, seen, owner.id)
