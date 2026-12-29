"""Starting a call in the browser: reserve the money, then hand out one ticket to connect."""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.requests import HTTPConnection

from app.audit.service import record
from app.calls import repository
from app.calls.ending import CALL_MINUTES, FREE_CALLS, TICKET_LIFE, cost_of, settle_abandoned
from app.calls.messages import room_for_stock
from app.calls.models import Call, CallSource, CallState, Direction
from app.calls.schemas import NewBrowserCall
from app.calls.spending import Cap, cap_in_the_way
from app.commerce.briefing import stock_note
from app.core.config import Settings
from app.core.deps import SessionFactoryDep, SettingsDep
from app.core.errors import Conflict, Unauthenticated, found
from app.core.ids import new_id
from app.core.quotas import require_room
from app.core.tenancy import acting_for, business_with
from app.core.transactions import begin_unique
from app.identity.access import access_rule
from app.identity.credentials import digest, new_token
from app.identity.models import Plan
from app.identity.repository import business
from app.playbooks import repository as playbooks
from app.playbooks.spec import Direction as PlaybookDirection
from app.playbooks.spec import PlaybookSpec
from app.runs.people import next_attempt
from app.sarvam.agents import VoiceAgents

CALLS_ARE_OFF = "All calls are switched off. None can start until they are switched on."
FREE_CALLS_USED = "You have used your free calls. Paid plans are coming soon."
_NOT_SET_UP = "Calls are not set up on this server yet, so none can start."


def why_no_calls(connection: HTTPConnection, settings: SettingsDep) -> str | None:
    if not settings.calls_enabled:
        return CALLS_ARE_OFF
    return _NOT_SET_UP if connection.app.state.voice_agents is None else None


WhyNoCalls = Annotated[str | None, Depends(why_no_calls)]


def voice_agents(connection: HTTPConnection, why_not: WhyNoCalls) -> VoiceAgents:
    """The kill switch: every step of a call depends on this, so none works while it is off."""
    if why_not:
        raise Conflict(why_not)
    agents: VoiceAgents = connection.app.state.voice_agents
    return agents


VoiceAgentsDep = Annotated[VoiceAgents, Depends(voice_agents)]
_ALREADY_OPEN = (
    "You already have a call open, maybe in another tab. End it there, then start again."
)
_REFUSALS = {
    Cap.BUSINESS: (
        "No call was started, because it could cost more than your business may spend."
        " Ask whoever runs this service to raise the limit."
    ),
    Cap.DAILY: (
        "No call was started, because it could pass today's spending limit. Try again tomorrow."
    ),
    Cap.TOTAL: (
        "No call was started, because it could pass the spending limit of this service."
        " Ask whoever runs it to raise the limit."
    ),
}


async def start_call(
    session: AsyncSession, settings: Settings, request: NewBrowserCall, tester_id: UUID
) -> UUID:
    call_id = new_id()
    async with begin_unique(session, Conflict(_ALREADY_OPEN)):
        version = found(
            await playbooks.version(session, request.playbook_id, request.version), "Playbook"
        )
        await repository.lock_spending(session)
        await settle_abandoned(session, new_call_by=tester_id)
        own = await business(session)
        plan = own.plan
        # A cap of its own takes the place of the number of calls.
        is_counted = plan is Plan.FREE and own.spend_cap_paise is None
        if is_counted and await repository.count_called(session) >= FREE_CALLS:
            raise Conflict(FREE_CALLS_USED)
        worst_paise = cost_of(timedelta(minutes=CALL_MINUTES[plan]))
        if cap := await cap_in_the_way(session, settings.spend_caps, worst_paise):
            raise Conflict(_REFUSALS[cap])
        await require_room(session, Call)
        person = request.run_person
        attempt = await next_attempt(session, person, version.id) if person else None
        outbound = PlaybookSpec.model_validate(version.spec).direction is PlaybookDirection.OUTBOUND
        call = Call(
            id=call_id,
            playbook_version_id=version.id,
            playbook_spec=version.spec,
            tester_id=tester_id,
            run_id=person.run_id if person else None,
            contact_id=person.contact_id if person else None,
            attempt=attempt,
            direction=Direction.OUTBOUND if outbound or person else Direction.INBOUND,
            source=CallSource.BROWSER,
            state=CallState.QUEUED,
            cost_paise=worst_paise,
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
    business_id: UUID
    spec: PlaybookSpec
    limit: timedelta
    message: str | None = None
    stock: str = ""


@access_rule
async def ticket_holder(
    sessions: SessionFactoryDep, _: VoiceAgentsDep, ticket: str = ""
) -> AsyncIterator[LiveCall]:
    """Admits whoever holds a ticket, once. It stands for the staff member who started the call.

    The whole call then works for that person's business.
    """
    refusal = Unauthenticated("This ticket is not valid. Start a new call.")
    now = datetime.now(UTC)
    async with sessions() as session:
        business_id = await business_with(session, Call.nonce_hash, digest(ticket))
    if business_id is None:
        raise refusal
    with acting_for(business_id):
        async with sessions() as session, session.begin():
            begun = await repository.begin_call(
                session, digest(ticket), created_after=now - TICKET_LIFE, now=now
            )
            if begun is None:
                raise refusal
            spec = PlaybookSpec.model_validate(begun.playbook_spec)
            if begun.run_id is None and spec.direction is PlaybookDirection.BOTH:
                # Outside a run, the tester plays someone who calls us.
                spec = spec.model_copy(update={"direction": PlaybookDirection.INBOUND})
            stock = await stock_note(session, spec, room_for_stock(spec))
            limit = timedelta(minutes=CALL_MINUTES[(await business(session)).plan])
        yield LiveCall(begun.id, business_id, spec, limit, begun.message, stock)
