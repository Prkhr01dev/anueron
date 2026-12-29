from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, WebSocket, status
from fastapi.responses import FileResponse

from app.calls import browser, export, relay, service
from app.calls.browser import LiveCall, VoiceAgentsDep, WhyNoCalls
from app.calls.schemas import (
    BrowserCalls,
    CallDetail,
    CallExport,
    CallFilter,
    CallSummary,
    ConnectUrl,
    NewBrowserCall,
    StartedCall,
)
from app.calls.starting import StartingCallsDep
from app.core.deps import SessionDep, SessionFactoryDep, SettingsDep
from app.core.paging import AnyRow, Page, Slice
from app.core.spreadsheets import XLSX_RESPONSE, download
from app.identity.access import Owner, Staff

router = APIRouter(tags=["calls"])
NO_STORE = {"Cache-Control": "no-store"}


@router.get("/browser-calls")
async def read_browser_calls(_: Staff, why_not: WhyNoCalls) -> BrowserCalls:
    """Whether a call can start at all, before anyone is asked for their microphone."""
    return BrowserCalls(why_not=why_not)


@router.post("/browser-calls", status_code=status.HTTP_201_CREATED)
async def start_browser_call(
    new_call: NewBrowserCall,
    staff: Staff,
    _: VoiceAgentsDep,
    session: SessionDep,
    settings: SettingsDep,
    request: Request,
) -> StartedCall:
    call_id = await browser.start_call(session, settings, new_call, staff.id)
    base_url = f"{settings.app_origin}{request.url.path}/{call_id}/sdk/"
    return StartedCall(id=call_id, base_url=base_url)


# The SDK builds this path itself. Whatever IDs the page gave it are ignored.
@router.get("/browser-calls/{call_id}/sdk/orgs/{org}/workspaces/{workspace}/apps/{agent}/url")
async def connect_url(
    call_id: UUID,
    staff: Staff,
    _: VoiceAgentsDep,
    session: SessionDep,
    settings: SettingsDep,
    request: Request,
    response: Response,
) -> ConnectUrl:
    ticket = await browser.issue_ticket(session, call_id, staff.id)
    response.headers.update(NO_STORE)
    path = request.app.url_path_for(relay_call.__name__)
    return ConnectUrl(
        url=f"{settings.websocket_origin}{path}?ticket={ticket}", reference_id=call_id
    )


@router.websocket("/browser-calls/ws")
async def relay_call(
    websocket: WebSocket,
    call: Annotated[LiveCall, Depends(browser.ticket_holder)],
    sessions: SessionFactoryDep,
    agents: VoiceAgentsDep,
    starting: StartingCallsDep,
) -> None:
    await relay.carry(websocket, call, sessions, agents, starting)


@router.get("/calls", response_model=Page[CallSummary])
async def list_calls(
    _: Staff, session: SessionDep, query: Annotated[CallFilter, Query()]
) -> Slice[AnyRow]:
    return await service.list_calls(session, query)


# Before the route below, which would take the name for an ID.
@router.get("/calls/export.xlsx", response_class=Response, responses=XLSX_RESPONSE)
async def export_calls(
    staff: Staff,
    session: SessionDep,
    settings: SettingsDep,
    query: Annotated[CallExport, Query()],
) -> Response:
    return await download(await export.export_calls(session, query, staff.id, settings.app_origin))


@router.get("/calls/{call_id}")
async def get_call(call_id: UUID, _: Staff, session: SessionDep) -> CallDetail:
    return await service.get_call(session, call_id)


@router.get("/calls/{call_id}/recording", response_class=FileResponse)
async def play_recording(
    call_id: UUID, _: Owner, session: SessionDep, settings: SettingsDep
) -> FileResponse:
    path = await service.saved_recording(session, settings.data_dir, call_id)
    return FileResponse(path, media_type="audio/wav", headers=NO_STORE)
