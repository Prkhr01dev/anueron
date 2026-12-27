"""Deletes what is older than we may keep it (SECURITY 11). Off until PURGE_ENABLED is set."""

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import SessionFactory
from app.core.logging import log_event, log_failure
from app.core.tenancy import across_businesses, acting_for
from app.identity.repository import business_ids
from app.privacy import repository
from app.privacy.erasure import Eraser, StillInUse

RETENTION = timedelta(days=45)
INTERVAL_SECONDS = 3600
# The rest waits for the next round, so one round can never hold the database for long.
_MOST_PER_ROUND = 500


@dataclass(frozen=True)
class Purged:
    calls: int
    contacts: int
    postponed: int


async def purge_forever(sessions: SessionFactory, eraser: Eraser) -> None:
    while True:
        try:
            async with sessions() as session, session.begin(), across_businesses(session):
                everyone = await business_ids(session)
        except Exception as error:  # noqa: BLE001 - outlives a database restart
            log_failure("purge.failed", error)
            everyone = []
        for business_id in everyone:
            try:
                with acting_for(business_id):
                    await purge_expired(sessions, eraser, datetime.now(UTC))
            except Exception as error:  # noqa: BLE001 - one business must not keep the others' data
                log_failure("purge.failed", error, business_id=business_id)
        await asyncio.sleep(INTERVAL_SECONDS)


async def purge_expired(sessions: SessionFactory, eraser: Eraser, now: datetime) -> Purged:
    """Of one business. Each call and person has a transaction, so a busy one keeps no other."""
    before = now - RETENTION
    async with sessions() as session:
        calls = await repository.expired_calls(session, before, _MOST_PER_ROUND)
    erased_calls = [await _erase_call(sessions, eraser, call_id) for call_id in calls]
    async with sessions() as session:
        contacts = await repository.expired_contacts(session, before, _MOST_PER_ROUND)
    erased_contacts = [
        await _erase_contact(sessions, eraser, contact_id, before) for contact_id in contacts
    ]
    async with sessions() as session, session.begin():
        await repository.forget_interactions(session, before)
        await repository.delete_old_chats(session, before)
    done = [*erased_calls, *erased_contacts]
    purged = Purged(sum(erased_calls), sum(erased_contacts), len(done) - sum(done))
    log_event("purge.ran", calls=purged.calls, contacts=purged.contacts, postponed=purged.postponed)
    return purged


async def _erase_call(sessions: SessionFactory, eraser: Eraser, call_id: UUID) -> bool:
    try:
        async with sessions() as session, session.begin():
            if call := await repository.lock_call(session, call_id):
                await eraser.erase(session, [call])
            return call is not None
    except StillInUse:
        return False
    except Exception as error:  # noqa: BLE001 - one broken call must not keep all later ones
        log_failure("purge.call_failed", error, call_id=call_id)
        return False


async def _erase_contact(
    sessions: SessionFactory, eraser: Eraser, contact_id: UUID, before: datetime
) -> bool:
    try:
        async with sessions() as session, session.begin():
            calls = await repository.lock_calls_of(session, contact_id)
            await repository.lock_contact(session, contact_id)
            if not await _is_still_expired(session, contact_id, before):
                return False
            await eraser.erase(session, calls, contact_id)
            return True
    except StillInUse:
        return False
    except Exception as error:  # noqa: BLE001 - as above
        log_failure("purge.contact_failed", error, contact_id=contact_id)
        return False


async def _is_still_expired(session: AsyncSession, contact_id: UUID, before: datetime) -> bool:
    """A new call may have come in since the list was made."""
    return contact_id in await repository.expired_contacts(session, before, 1, contact_id)
