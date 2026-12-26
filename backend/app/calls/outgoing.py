"""How a phone call we made has ended, from Sarvam's webhook or its list of attempts."""

import hmac
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls import repository
from app.calls.ending import close_unheard, end_phone_call
from app.calls.models import CallSource
from app.calls.repository import AWAITING_OUTCOME
from app.identity.credentials import digest


@dataclass(frozen=True)
class Outcome:
    """A hint. Without an interaction, nobody was reached."""

    interaction_id: str | None
    length: timedelta
    attempt_id: str


async def knows_nonce(session: AsyncSession, call_id: UUID, nonce: str) -> bool:
    """Only Sarvam was told it, when it was asked to make this call (SECURITY W1)."""
    call = await repository.call(session, call_id)
    # A browser call keeps the hash of its ticket in the same place.
    expected = call.nonce_hash if call and call.source is CallSource.PHONE else None
    return expected is not None and hmac.compare_digest(digest(nonce), expected)


async def record_outcome(session: AsyncSession, call_id: UUID, outcome: Outcome) -> None:
    """Joins the transaction. The first outcome counts, and repeating it changes nothing."""
    call = await repository.lock_call(session, call_id)
    if call is None or call.state not in AWAITING_OUTCOME or call.started_at is None:
        return
    call.provider_attempt_id = outcome.attempt_id
    call.interaction_id = outcome.interaction_id
    await end_phone_call(session, call, ended_at=call.started_at + outcome.length)


async def give_up(session: AsyncSession, call_id: UUID, *, may_have_talked: bool) -> None:
    """Joins the transaction. Without any record at Sarvam, nobody was reached."""
    call = await repository.lock_call(session, call_id)
    if call is None or call.state not in AWAITING_OUTCOME or call.started_at is None:
        return
    if may_have_talked:
        await close_unheard(session, call)
    else:
        await end_phone_call(session, call, ended_at=call.started_at)
