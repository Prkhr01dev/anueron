from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response

from app.core.deps import SettingsDep
from app.core.limits import ClientIp, LimitsDep
from app.core.paging import PageQuery
from app.demo import service
from app.demo.access import DemoSession
from app.demo.schemas import DemoCallDetail, DemoCalls
from app.evidence.ranges import ranged
from app.identity.access import public

router = APIRouter(prefix="/demo", tags=["demo"], dependencies=[Depends(public)])


@router.get("/calls")
async def list_demo_calls(session: DemoSession, page: PageQuery) -> DemoCalls:
    return await service.list_calls(session, page)


@router.get("/calls/{call_id}")
async def get_demo_call(
    call_id: UUID, session: DemoSession, settings: SettingsDep
) -> DemoCallDetail:
    return await service.get_call(session, settings.data_dir, call_id)


@router.get(
    "/values/{value_id}/clip",
    response_class=Response,
    responses={status: {"content": {"audio/wav": {}}} for status in (200, 206)},
)
async def play_demo_clip(
    value_id: UUID,
    session: DemoSession,
    settings: SettingsDep,
    request: Request,
    limits: LimitsDep,
    ip: ClientIp,
) -> Response:
    limits.demo_clip_by_ip.hit(ip)
    clip = await service.get_clip(session, settings.data_dir, value_id)
    return ranged(request, clip, "audio/wav", {"Cache-Control": "no-store"})
