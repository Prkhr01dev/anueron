from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.deps import SettingsDep
from app.core.limits import ClientIp, LimitsDep
from app.core.paging import PageQuery
from app.demo import service
from app.demo.access import DEMO_COOKIE, DemoSession, pass_for
from app.demo.schemas import DemoCallDetail, DemoCalls, DemoVisit
from app.evidence.ranges import ranged
from app.identity.access import public

router = APIRouter(prefix="/demo", tags=["demo"], dependencies=[Depends(public)])
VISIT_SECONDS = 7 * 24 * 60 * 60


@router.post("/visit", status_code=status.HTTP_204_NO_CONTENT)
async def visit_demo(
    visit: DemoVisit, response: Response, settings: SettingsDep, limits: LimitsDep, ip: ClientIp
) -> None:
    """Trades the key of the private link for a cookie, which the player of a clip sends too."""
    limits.demo_visit_by_ip.hit(ip)
    response.set_cookie(
        DEMO_COOKIE,
        pass_for(settings, visit.key.get_secret_value()),
        max_age=VISIT_SECONDS,
        path="/api/v1/demo",
        httponly=True,
        secure=True,
        samesite="lax",
    )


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
