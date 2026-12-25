"""Starting a call in the browser: reserve the money, then hand out one ticket to connect."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import HTTPConnection

from app.audit.service import record
from app.calls import repository
from app.calls.ending import MAX_COST_PAISE, TICKET_LIFE, settle_abandoned
from app.calls.models import Call, CallSource, CallState, Direction
from app.calls.schemas import NewBrowserCall
from app.core.config import Settings
from app.core.deps import SessionFactoryDep, SettingsDep
from app.core.errors import Conflict, Unauthenticated, found
from app.core.ids import new_id
from app.core.transactions import begin_unique
from app.identity.access import access_rule
from app.identity.credentials import digest, new_token
from app.playbooks import repository as playbooks
from app.playbooks.spec import Direction as PlaybookDirection
from app.playbooks.spec import PlaybookSpec
from app.sarvam.agents import VoiceAgents


def voice_agents(connection: HTTPConnection, settings: SettingsDep) -> VoiceAgents:
    """The kill switch: every step of a call depends on this, so none works while it is off."""
    agents: VoiceAgents | None = connection.app.state.voice_agents
    if not settings.calls_enabled:
        raise Conflict("Calls are switched off. Set CALLS_ENABLED=true to allow them.")
    if agents is None:
        raise Conflict("Calls need the SARVAM settings listed in .env.example.")
    return agents


VoiceAgentsDep = Annotated[VoiceAgents, Depends(voice_agents)]


async def start_call(
    session: AsyncSession, settings: Settings, request: NewBrowserCall, tester_id: UUID
) -> UUID:
    call_id = new_id()
    async with begin_unique(session, Conflict("You already have a call open. End it first.")):
        version = found(
            await playbooks.version(session, request.playbook_id, request.version), "Playbook"
        )
        await repository.lock_spending(session)
        await settle_abandoned(session, new_call_by=tester_id)
        if await repository.spent_paise(session) + MAX_COST_PAISE > settings.spend_cap_paise:
            raise Conflict("This call could pass the spend cap. Raise SPEND_CAP_PAISE to go on.")
        outbound = PlaybookSpec.model_validate(version.spec).direction is PlaybookDirection.OUTBOUND
        call = Call(
            id=call_id,
            playbook_version_id=version.id,
            playbook_spec=version.spec,
            tester_id=tester_id,
            direction=Direction.OUTBOUND if outbound else Direction.INBOUND,
            source=CallSource.BROWSER,
            state=CallState.QUEUED,
            cost_paise=MAX_COST_PAISE,
        )
        session.add(call)
        record(session, tester_id, "call.started", call_id, version=version.version)
    return call_id


async def issue_ticket(session: AsyncSession, call_id: UUID, tester_id: UUID) -> str:
    """Replaces any earlier ticket of this call. Only its hash is stored."""
    ticket = new_token()
    async with session.begin():
        call = await repository.lock_call(session, call_id)
        call = found(call if call and call.tester_id == tester_id else None, "Call")
        if call.state is not CallState.QUEUED or call.created_at < datetime.now(UTC) - TICKET_LIFE:
            raise Conflict("This call has started or expired. Start a new one.")
        call.nonce_hash = digest(ticket)
    return ticket


@dataclass(frozen=True)
class LiveCall:
    id: UUID
    spec: PlaybookSpec


@access_rule
async def ticket_holder(
    sessions: SessionFactoryDep, _: VoiceAgentsDep, ticket: str = ""
) -> LiveCall:
    """Admits whoever holds a ticket, once. It stands for the staff member who started the call."""
    now = datetime.now(UTC)
    async with sessions() as session, session.begin():
        begun = await repository.begin_call(
            session, digest(ticket), created_after=now - TICKET_LIFE, now=now
        )
    if begun is None:
        raise Unauthenticated("This ticket is not valid. Start a new call.")
    call_id, spec = begun
    return LiveCall(call_id, PlaybookSpec.model_validate(spec))
