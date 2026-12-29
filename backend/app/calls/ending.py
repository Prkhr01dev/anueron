"""The only place that ends a call, so its state, cost and next job always agree."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from math import ceil
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls import repository
from app.calls.models import Call, CallState
from app.core.logging import log_event
from app.identity.models import Plan
from app.jobs.queue import enqueue

TICKET_LIFE = timedelta(minutes=2)
CALL_MINUTES = {Plan.FREE: 2, Plan.FULL: 3}
FREE_CALLS = 3
CALL_LIMIT = timedelta(minutes=max(CALL_MINUTES.values()))
FETCH_RECORDING = "fetch_recording"
_MARGIN = timedelta(minutes=1)
_AGENT_PAISE, _SPEECH_PAISE = 350, 100


def cost_of(length: timedelta) -> int:
    """Of a browser call, which cannot pass its limit."""
    return _billed(min(length, CALL_LIMIT))


def _billed(length: timedelta) -> int:
    """Both services bill by the minute, and a started minute counts."""
    return max(1, ceil(length / timedelta(minutes=1))) * (_AGENT_PAISE + _SPEECH_PAISE)


MAX_COST_PAISE = cost_of(CALL_LIMIT)


async def finish(session: AsyncSession, call_id: UUID, *, opened: bool) -> None:
    """`opened`: whether Sarvam accepted the connection, and so may bill it."""
    async with session.begin():
        call = await repository.lock_call(session, call_id)
        if call and call.state is CallState.IN_PROGRESS and call.started_at:
            # The clock may have been set back since.
            now = max(datetime.now(UTC), call.started_at)
            # Never above the reservation: a call may end a moment after its limit.
            cost = min(cost_of(now - call.started_at), call.cost_paise or 0) if opened else 0
            await _end(session, call, ended_at=now, cost_paise=cost)


async def end_phone_call(session: AsyncSession, call: Call, *, ended_at: datetime) -> None:
    """Joins the transaction. Sarvam alone limits how long a phone call lasts."""
    length = ended_at - (call.started_at or ended_at)
    await _end(session, call, ended_at=ended_at, cost_paise=_billed(length))


async def close_unheard(session: AsyncSession, call: Call) -> None:
    """Joins the transaction. Somebody may have talked, but nobody can say in which conversation.

    So the person counts as reached, and the full reservation stays.
    """
    call.ended_at, call.state = call.started_at, CallState.ENDED_EARLY
    log_event("call.unheard", call_id=call.id)


async def businesses_to_settle(session: AsyncSession) -> Sequence[UUID]:
    """Across businesses."""
    return await repository.businesses_with_abandoned(session, **_too_old())


def _too_old() -> dict[str, datetime]:
    now = datetime.now(UTC)
    return {"queued_before": now - TICKET_LIFE, "started_before": now - CALL_LIMIT - _MARGIN}


async def settle_abandoned(session: AsyncSession, *, new_call_by: UUID | None = None) -> None:
    """Ends calls whose browser never came, or whose server stopped. Joins the transaction.

    A tester who starts a new call has given up on one that never connected.
    """
    for call in await repository.lock_abandoned(session, **_too_old(), new_call_by=new_call_by):
        if call.started_at:
            # Nobody knows when it really ended, so the full reservation stays.
            reserved = call.cost_paise or 0
            await _end(session, call, ended_at=call.started_at + CALL_LIMIT, cost_paise=reserved)
        else:
            call.state, call.cost_paise, call.nonce_hash = CallState.CANCELLED, 0, None
            log_event("call.cancelled", call_id=call.id)


async def _end(session: AsyncSession, call: Call, *, ended_at: datetime, cost_paise: int) -> None:
    call.ended_at = ended_at
    if call.interaction_id:
        call.state, call.cost_paise = CallState.PROCESSING, cost_paise
        await enqueue(session, FETCH_RECORDING, call.id)
    else:
        # Sarvam's records show a call it never confirmed to us, so its first minute counts.
        call.state, call.cost_paise = CallState.NOT_REACHED, min(cost_paise, _AGENT_PAISE)
    log_event("call.ended", call_id=call.id, state=call.state)
