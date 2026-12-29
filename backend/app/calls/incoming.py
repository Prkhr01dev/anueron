"""Phone calls people make to us: what the agent should say, and the record afterwards."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls import incoming_repository as repository
from app.calls.ending import end_phone_call
from app.calls.incoming_schemas import Briefing, StartOfCall
from app.calls.messages import briefing, room_for_stock
from app.calls.models import CallSource, CallState, Direction, PhoneLine
from app.calls.starting import StartingCalls
from app.commerce.briefing import stock_note
from app.core.config import Settings
from app.core.errors import found
from app.core.ids import new_id
from app.core.logging import log_event
from app.core.phone import SealedPhone, normalise_phone, open_phone, seal_phone
from app.core.tenancy import across_businesses, acting_for
from app.identity.repository import may_reach_people
from app.playbooks import repository as playbooks
from app.playbooks.models import PlaybookVersion
from app.playbooks.spec import Direction as PlaybookDirection
from app.playbooks.spec import PlaybookSpec

NO_PLAYBOOK = "Playbook for this number"


@dataclass(frozen=True)
class FinishedCall:
    """What Sarvam says about a call. All of it is a hint, and `caller` proves nobody's identity."""

    interaction_id: str
    dialled: str | None
    caller: str | None
    started_at: datetime
    ended_at: datetime


async def brief_agent(
    session: AsyncSession, settings: Settings, starting: StartingCalls, call: StartOfCall
) -> Briefing:
    """Read-only. The call is recorded when it ends, from a signed event."""
    dialled = call.agent_phone_number
    by_phone = sealed(call.user_identifier, settings) is not None
    our_id = _our_id(call.user_identifier)
    ours = None
    if our_id:
        ours = starting.of(our_id)
    elif not by_phone:
        ours = starting.take()
    log_event(
        "call.briefed",
        for_browser=ours is not None,
        names_call=our_id is not None,
        by_phone=by_phone,
        has_number=sealed(dialled, settings) is not None,
    )
    # A browser call that is over must not get the briefing of a phone line.
    if ours or our_id:
        return found(ours, "Call")
    async with session.begin(), across_businesses(session):
        business_id = found(await _business_answering(session, settings, dialled), NO_PLAYBOOK)
    with acting_for(business_id):
        async with session.begin():
            is_allowed = await may_reach_people(session)
            line = await _line(session, settings, dialled) if is_allowed else None
            line = found(line, NO_PLAYBOOK)
            version = await inbound_version(session, line.playbook_id, datetime.now(UTC))
            version = found(version, NO_PLAYBOOK)
            manager = _manager_phone(line, settings)
            spec = PlaybookSpec.model_validate(version.spec)
            # Also for a playbook that works in both directions.
            spec = spec.model_copy(update={"direction": PlaybookDirection.INBOUND})
            stock = await stock_note(session, spec, room_for_stock(spec))
    return briefing(spec, business_id, stock=stock, manager_phone=manager)


def _our_id(identifier: str | None) -> UUID | None:
    try:
        return UUID(identifier or "")
    except ValueError:
        return None


async def business_of(session: AsyncSession, settings: Settings, call: FinishedCall) -> UUID | None:
    """Whose call it was. Once saved it stays theirs, even if the number has moved since."""
    async with session.begin(), across_businesses(session):
        business_id = await repository.business_of_call(session, call.interaction_id)
        if business_id is None:
            business_id = await _business_answering(session, settings, call.dialled)
    if business_id is None:
        log_event("call.not_ours")
    return business_id


async def _business_answering(
    session: AsyncSession, settings: Settings, dialled: str | None
) -> UUID | None:
    """Across businesses. Without a readable number, only a single line leaves no doubt."""
    if phone := sealed(dialled, settings):
        return await repository.business_of_line(session, phone.hash)
    return await repository.business_of_only_line(session)


async def record_call(session: AsyncSession, settings: Settings, call: FinishedCall) -> UUID | None:
    """Joins a transaction of the call's own business. Repeating it changes nothing.

    None when no playbook answers.
    """
    if saved := await repository.call_id_of(session, call.interaction_id):
        return saved
    version = await _answering(session, settings, call.dialled, call.started_at)
    if version is None:
        log_event("call.not_ours")
        return None
    caller = sealed(call.caller, settings)
    record = await repository.add_call(
        session,
        id=new_id(),
        playbook_version_id=version.id,
        playbook_spec=version.spec,
        contact_id=await repository.caller(session, caller) if caller else None,
        direction=Direction.INBOUND,
        source=CallSource.PHONE,
        state=CallState.IN_PROGRESS,
        interaction_id=call.interaction_id,
        started_at=call.started_at,
    )
    if record is None:
        return await repository.call_id_of(session, call.interaction_id)
    await end_phone_call(session, record, ended_at=max(call.started_at, call.ended_at))
    return record.id


async def inbound_version(
    session: AsyncSession, playbook_id: UUID, at: datetime
) -> PlaybookVersion | None:
    version = await playbooks.newest_published(session, playbook_id, at)
    if version is None or version.spec["direction"] == PlaybookDirection.OUTBOUND:
        return None
    return version


async def _answering(
    session: AsyncSession, settings: Settings, dialled: str | None, at: datetime
) -> PlaybookVersion | None:
    line = await _line(session, settings, dialled)
    return await inbound_version(session, line.playbook_id, at) if line else None


async def _line(session: AsyncSession, settings: Settings, dialled: str | None) -> PhoneLine | None:
    if phone := sealed(dialled, settings):
        return await repository.line(session, phone.hash)
    return await repository.only_line(session)


def _manager_phone(line: PhoneLine, settings: Settings) -> str:
    if line.manager_phone_encrypted is None or line.manager_phone_hash is None:
        return ""
    return open_phone(line.manager_phone_encrypted, line.manager_phone_hash, settings)


def sealed(number: str | None, settings: Settings) -> SealedPhone | None:
    """None for a withheld or unreadable number, which must not lose the call."""
    try:
        return seal_phone(normalise_phone(number or ""), settings)
    except ValueError:
        return None
