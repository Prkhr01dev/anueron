from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.core.deps import SessionDep, SettingsDep
from app.core.tenancy import business_in_force
from app.demo import sharing
from app.demo.sharing_schemas import ShareCall, Sharing
from app.identity.access import Owner

router = APIRouter(prefix="/calls/{call_id}/public-demo", tags=["demo"])


async def has_demo(_: Owner, settings: SettingsDep) -> bool:
    """Whether the public demo shows this business."""
    chosen = settings.demo_business_id
    return chosen is not None and chosen == business_in_force()


HasDemo = Annotated[bool, Depends(has_demo)]


@router.get("")
async def read_sharing(call_id: UUID, _: Owner, session: SessionDep, has_demo: HasDemo) -> Sharing:
    return await sharing.read_sharing(session, call_id, has_demo=has_demo)


@router.put("", status_code=status.HTTP_204_NO_CONTENT)
async def share_call(
    call_id: UUID, wanted: ShareCall, owner: Owner, session: SessionDep, has_demo: HasDemo
) -> None:
    await sharing.share(session, call_id, wanted, owner.id, has_demo=has_demo)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def stop_sharing(call_id: UUID, owner: Owner, session: SessionDep) -> None:
    await sharing.stop_sharing(session, call_id, owner.id)
