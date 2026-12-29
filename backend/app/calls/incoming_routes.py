from collections.abc import Sequence
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.calls import incoming, incoming_lines
from app.calls.incoming_schemas import (
    Briefing,
    LineAssignment,
    LineManager,
    LinePlaybook,
    PhoneLineDetail,
    StartOfCall,
)
from app.calls.starting import StartingCallsDep
from app.core.deps import SessionDep, SettingsDep
from app.core.limits import ClientIp, LimitsDep
from app.core.paging import AnyRow
from app.identity.access import Owner, voice_agent

router = APIRouter(tags=["incoming calls"])


@router.post("/voice/on-start", dependencies=[Depends(voice_agent)])
async def brief_agent(
    call: StartOfCall,
    session: SessionDep,
    settings: SettingsDep,
    starting: StartingCallsDep,
    ip: ClientIp,
    limits: LimitsDep,
) -> Briefing:
    limits.call_start_by_ip.hit(ip)
    return await incoming.brief_agent(session, settings, starting, call)


@router.get("/phone-lines", response_model=list[PhoneLineDetail])
async def list_phone_lines(_: Owner, session: SessionDep) -> Sequence[AnyRow]:
    return await incoming_lines.list_lines(session)


@router.put("/phone-lines", status_code=status.HTTP_204_NO_CONTENT)
async def assign_phone_line(
    line: LineAssignment, owner: Owner, session: SessionDep, settings: SettingsDep
) -> None:
    await incoming_lines.assign_line(session, settings, line, owner.id)


@router.put("/phone-lines/{line_id}/playbook", status_code=status.HTTP_204_NO_CONTENT)
async def set_line_playbook(
    line_id: UUID, wanted: LinePlaybook, owner: Owner, session: SessionDep
) -> None:
    await incoming_lines.set_playbook(session, line_id, wanted.playbook_id, owner.id)


@router.put("/phone-lines/{line_id}/manager", status_code=status.HTTP_204_NO_CONTENT)
async def set_line_manager(
    line_id: UUID, manager: LineManager, owner: Owner, session: SessionDep, settings: SettingsDep
) -> None:
    await incoming_lines.set_manager(session, settings, line_id, manager.phone, owner.id)


@router.delete("/phone-lines/{line_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_phone_line(line_id: UUID, owner: Owner, session: SessionDep) -> None:
    await incoming_lines.remove_line(session, line_id, owner.id)
