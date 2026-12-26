from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.core.deps import SessionDep, SettingsDep
from app.evidence.ranges import ranged
from app.identity.access import Staff
from app.opt_outs import service
from app.opt_outs.schemas import ContactOptOuts

router = APIRouter(tags=["opt-outs"])


@router.get("/contacts/{contact_id}/opt-outs")
async def list_opt_outs(contact_id: UUID, _: Staff, session: SessionDep) -> ContactOptOuts:
    return ContactOptOuts(items=await service.opt_outs_of_contact(session, contact_id))


@router.get(
    "/calls/{call_id}/opt-out/clip",
    response_class=Response,
    responses={status: {"content": {"audio/wav": {}}} for status in (200, 206)},
)
async def play_opt_out(
    call_id: UUID, _: Staff, session: SessionDep, settings: SettingsDep, request: Request
) -> Response:
    clip = await service.get_clip(session, settings.data_dir, call_id)
    return ranged(request, clip, "audio/wav", {"Cache-Control": "no-store"})
