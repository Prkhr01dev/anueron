"""Finds phone calls whose webhook never arrived, incoming and outgoing."""

import asyncio
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from uuid import UUID

from app.calls import incoming_repository as repository
from app.calls import outgoing
from app.calls.incoming import FinishedCall, business_of, record_call, sealed
from app.calls.outgoing import Outcome
from app.calls.repository import (
    AwaitedCall,
    awaiting_outcome,
    businesses_awaiting_outcome,
    known_attempts,
)
from app.core.config import Settings
from app.core.deps import SessionFactory
from app.core.external import ExternalFailure
from app.core.logging import log_event, log_failure
from app.core.tenancy import across_businesses, acting_for
from app.sarvam.agents import MOST_LISTED, Attempt, Interaction, VoiceAgents

LOOK_BACK = timedelta(days=3)
# Time for the webhook to arrive first.
GRACE = timedelta(minutes=5)
# How far apart our own time of a dialling and Sarvam's may be.
_SAME_CALL_BEFORE, _SAME_CALL_AFTER = timedelta(minutes=1), timedelta(minutes=5)
INTERVAL_SECONDS = 600
# After this long without a record at Sarvam, an outgoing call is taken as never made.
GIVE_UP = timedelta(days=1)


async def reconcile_forever(
    sessions: SessionFactory, agents: VoiceAgents, settings: Settings
) -> None:
    while True:
        # Each asks Sarvam for another list, so one that fails says nothing about the other.
        for search in (reconcile_calls, reconcile_outgoing):
            try:
                await search(sessions, agents, settings)
            except ExternalFailure as failure:
                log_event("reconcile.failed", error=failure.code)
            except Exception as error:  # noqa: BLE001 - outlives a database restart
                log_failure("reconcile.failed", error)
        await asyncio.sleep(INTERVAL_SECONDS)


async def reconcile_calls(
    sessions: SessionFactory, agents: VoiceAgents, settings: Settings
) -> None:
    now = datetime.now(UTC)
    listed = await agents.interactions(now - LOOK_BACK, now)
    ended = [
        call for each in listed if (call := _phone_call(each)) and call.ended_at <= now - GRACE
    ]
    async with sessions() as session, session.begin(), across_businesses(session):
        saved = await repository.recorded(session, [call.interaction_id for call in ended])
    for call in ended:
        if call.interaction_id in saved:
            continue
        try:
            async with sessions() as session:
                business_id = await business_of(session, settings, call)
            if business_id is None:
                continue
            with acting_for(business_id):
                async with sessions() as session, session.begin():
                    call_id = await record_call(session, settings, call)
        except Exception as error:  # noqa: BLE001 - one bad call must not hide the others
            log_failure("reconcile.call_failed", error)
            continue
        if call_id:
            log_event("call.recovered", call_id=call_id)
    await _note_handovers(sessions, listed)


async def _note_handovers(sessions: SessionFactory, listed: Sequence[Interaction]) -> None:
    """The webhook does not say whether the manager answered. Only this list does."""
    for each in listed:
        if not each.forwarded_calls:
            continue
        answered = any(transfer.status == "connected" for transfer in each.forwarded_calls)
        try:
            async with sessions() as session, session.begin(), across_businesses(session):
                business_id = await repository.business_of_call(session, each.interaction_id)
            if business_id is None:
                continue
            with acting_for(business_id):
                async with sessions() as session, session.begin():
                    await repository.note_handover(session, each.interaction_id, answered=answered)
        except Exception as error:  # noqa: BLE001 - one bad call must not hide the others
            log_failure("reconcile.handover_failed", error)


async def reconcile_outgoing(
    sessions: SessionFactory, agents: VoiceAgents, settings: Settings
) -> None:
    now = datetime.now(UTC)
    awaited = await _awaited_calls(sessions, now)
    # A call dialled just now may still hear from its webhook. It only shows whose attempt is whose.
    overdue = [each for each in awaited if each.call.started_at < now - GRACE]
    if not overdue:
        return
    first = min(each.call.started_at for each in overdue)
    attempts = await agents.attempts(first - _SAME_CALL_BEFORE, now)
    found, unclear = await _match(sessions, awaited, attempts, settings)
    # A list that was cut says nothing about a call that is not in it.
    is_whole = len(attempts) < MOST_LISTED
    for each in overdue:
        attempt = found.get(each.call.id)
        try:
            with acting_for(each.business_id):
                async with sessions() as session, session.begin():
                    if attempt and (outcome := _outcome(attempt)):
                        await outgoing.record_outcome(session, each.call.id, outcome)
                    elif each.call.started_at < now - GIVE_UP:
                        may_have_talked = attempt is not None or each.call.id in unclear
                        if may_have_talked or is_whole:
                            await outgoing.give_up(
                                session, each.call.id, may_have_talked=may_have_talked
                            )
        except Exception as error:  # noqa: BLE001 - one bad call must not hide the others
            log_failure("reconcile.call_failed", error, call_id=each.call.id)


@dataclass(frozen=True)
class _Awaited:
    business_id: UUID
    call: AwaitedCall


async def _awaited_calls(sessions: SessionFactory, now: datetime) -> list[_Awaited]:
    async with sessions() as session, session.begin(), across_businesses(session):
        waiting = await businesses_awaiting_outcome(session, started_before=now)
    awaited = []
    for business_id in waiting:
        with acting_for(business_id):
            async with sessions() as session:
                calls = await awaiting_outcome(session, started_before=now)
        awaited += [_Awaited(business_id, call) for call in calls]
    return awaited


async def _match(
    sessions: SessionFactory,
    awaited: Sequence[_Awaited],
    attempts: Sequence[Attempt],
    settings: Settings,
) -> tuple[dict[UUID, Attempt], set[UUID]]:
    """Which attempt is which call: by its ID or, without a clear answer, by number and time.

    All businesses share one line, and two of them may call the same person. So an attempt that
    already is somebody's call is left out. One that fits several calls is given to none, and those
    are returned apart.
    """
    by_id = {each.attempt_id: each for each in attempts}
    async with sessions() as session, session.begin(), across_businesses(session):
        taken = await known_attempts(session, by_id)
        interactions = [each.interaction_id for each in attempts if each.interaction_id]
        heard = await repository.recorded(session, interactions)
    free = [
        each
        for each in attempts
        if each.attempt_id not in taken and each.interaction_id not in heard
    ]
    matched: dict[UUID, Attempt] = {}
    unclear: set[UUID] = set()
    fitting: dict[str, list[UUID]] = defaultdict(list)
    for call in (each.call for each in awaited):
        if call.provider_attempt_id:
            if attempt := by_id.get(call.provider_attempt_id):
                matched[call.id] = attempt
        elif fits := [each for each in free if _fits(call, each, settings)]:
            nearest = min(fits, key=partial(_apart, call))
            fitting[nearest.attempt_id].append(call.id)
    for attempt_id, calls in fitting.items():
        if len(calls) == 1:
            matched[calls[0]] = by_id[attempt_id]
        else:
            unclear.update(calls)
            log_event("reconcile.attempt_unclear", calls=len(calls))
    return matched, unclear


def _apart(call: AwaitedCall, attempt: Attempt) -> timedelta:
    return abs((attempt.attempted_at or call.started_at) - call.started_at)


def _fits(call: AwaitedCall, attempt: Attempt, settings: Settings) -> bool:
    if attempt.channel_direction == "inbound" or attempt.attempted_at is None:
        return False
    earliest, latest = call.started_at - _SAME_CALL_BEFORE, call.started_at + _SAME_CALL_AFTER
    phone = sealed(attempt.user_contact, settings)
    return (
        phone is not None
        and phone.hash == call.phone_hash
        and earliest <= attempt.attempted_at <= latest
    )


def _outcome(attempt: Attempt) -> Outcome | None:
    """None while the call goes on, or for a status we do not know."""
    match attempt.connectivity_status:
        case "connected" if attempt.end_datetime and attempt.interaction_id:
            length = timedelta(seconds=attempt.duration_in_seconds or 0)
            return Outcome(attempt.interaction_id, length, attempt.attempt_id)
        case "no_answer" | "busy" | "failed":
            return Outcome(None, timedelta(0), attempt.attempt_id)
    return None


def _phone_call(listed: Interaction) -> FinishedCall | None:
    """The list also holds our browser calls, which came through no deployment."""
    if (
        listed.deployment_id is None
        or listed.channel_direction != "inbound"
        or _is_our_call_id(listed.user_identifier)
        or listed.start_datetime is None
        or listed.end_datetime is None
    ):
        return None
    return FinishedCall(
        interaction_id=listed.interaction_id,
        dialled=listed.bot_contact_identifier,
        caller=listed.user_contact,
        started_at=listed.start_datetime,
        ended_at=listed.end_datetime,
    )


def _is_our_call_id(user_identifier: str | None) -> bool:
    try:
        UUID(user_identifier or "")
    except ValueError:
        return False
    return True
