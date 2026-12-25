"""Phone calls people make to us: what the agent should say, and the record afterwards."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls import incoming_repository as repository
from app.calls.ending import end_phone_call
from app.calls.incoming_schemas import Briefing, StartOfCall
from app.calls.messages import agent_variables
from app.calls.models import CallSource, CallState, Direction
from app.core.config import Settings
from app.core.errors import found
from app.core.ids import new_id
from app.core.logging import log_event
from app.core.phone import SealedPhone, normalise_phone, seal_phone
from app.playbooks.disclosure import spoken_opening
from app.playbooks.models import PlaybookVersion
from app.playbooks.spec import Direction as PlaybookDirection
from app.playbooks.spec import PlaybookSpec


@dataclass(frozen=True)
class FinishedCall:
    """What Sarvam says about a call. All of it is a hint, and `caller` proves nobody's identity."""

    interaction_id: str
    dialled: str | None
    caller: str | None
    started_at: datetime
    ended_at: datetime


async def brief_agent(session: AsyncSession, settings: Settings, call: StartOfCall) -> Briefing:
    """Read-only. The call is recorded when it ends, from a signed event."""
    version = found(
        await _answering(session, settings, call.agent_phone_number, datetime.now(UTC)),
        "Playbook for this number",
    )
    spec = PlaybookSpec.model_validate(version.spec)
    return Briefing(opening=spoken_opening(spec), **agent_variables(spec))


async def record_call(session: AsyncSession, settings: Settings, call: FinishedCall) -> UUID | None:
    """Joins the transaction. Repeating it changes nothing. None when no playbook answers."""
    if saved := await repository.call_id_of(session, call.interaction_id):
        return saved
    version = await _answering(session, settings, call.dialled, call.started_at)
    if version is None:
        log_event("call.not_ours")
        return None
    caller = _sealed(call.caller, settings)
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
    version = await repository.newest_published(session, playbook_id, at)
    if version is None or version.spec["direction"] == PlaybookDirection.OUTBOUND:
        return None
    return version


async def _answering(
    session: AsyncSession, settings: Settings, dialled: str | None, at: datetime
) -> PlaybookVersion | None:
    """Without a readable number, only a business with a single line leaves no doubt."""
    if phone := _sealed(dialled, settings):
        playbook_id = await repository.playbook_of(session, phone.hash)
    else:
        playbook_id = await repository.playbook_of_only_line(session)
    return await inbound_version(session, playbook_id, at) if playbook_id else None


def _sealed(number: str | None, settings: Settings) -> SealedPhone | None:
    """None for a withheld or unreadable number, which must not lose the call."""
    try:
        return seal_phone(normalise_phone(number or ""), settings)
    except ValueError:
        return None
