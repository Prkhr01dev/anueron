"""Finds incoming calls whose webhook never arrived."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.calls import incoming_repository as repository
from app.calls.incoming import FinishedCall, record_call
from app.core.config import Settings
from app.core.deps import SessionFactory
from app.core.external import ExternalFailure
from app.core.logging import log_event, log_failure
from app.sarvam.agents import Interaction, VoiceAgents

LOOK_BACK = timedelta(days=3)
# Time for the webhook to arrive first.
GRACE = timedelta(minutes=5)
INTERVAL_SECONDS = 600


async def reconcile_forever(
    sessions: SessionFactory, agents: VoiceAgents, settings: Settings
) -> None:
    while True:
        try:
            await reconcile_calls(sessions, agents, settings)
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
    async with sessions() as session:
        saved = await repository.recorded(session, [call.interaction_id for call in ended])
    for call in ended:
        if call.interaction_id in saved:
            continue
        try:
            async with sessions() as session, session.begin():
                call_id = await record_call(session, settings, call)
        except Exception as error:  # noqa: BLE001 - one bad call must not hide the others
            log_failure("reconcile.call_failed", error)
            continue
        if call_id:
            log_event("call.recovered", call_id=call_id)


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
