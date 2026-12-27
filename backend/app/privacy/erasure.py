"""Deleting what a person said, and the person (SECURITY 11). Only a blocked number's hash stays."""

import asyncio
import hashlib
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.registry import ActionRegistry
from app.audit.service import record
from app.calls.models import Call, CallState
from app.calls.recording import recording_path
from app.contacts.models import Contact
from app.contacts.repository import suppress
from app.core.errors import Conflict, StaleVersion, found
from app.core.fields import FieldType
from app.privacy import repository
from app.privacy.schemas import ErasurePreview, SeenErasure

# With an unknown result it may still be going on, and Sarvam must first tell us how it ended.
_LIVE = (CallState.DIALING, CallState.DIAL_UNKNOWN, CallState.IN_PROGRESS)
# What a call becomes once nothing can happen to it any more.
_CLOSED = {CallState.QUEUED: CallState.CANCELLED, CallState.PROCESSING: CallState.ENDED_EARLY}


class StillInUse(Conflict):
    def __init__(self) -> None:
        super().__init__(
            "A call or message with this person is still in progress. Try again in a few minutes."
        )


@dataclass(frozen=True)
class Eraser:
    registry: ActionRegistry
    data_dir: Path

    async def preview(self, session: AsyncSession, contact_id: UUID) -> ErasurePreview:
        async with session.begin():
            contact = found(await session.get(Contact, contact_id), "Contact")
            return await _preview(session, contact)

    async def erase_contact(
        self, session: AsyncSession, contact_id: UUID, seen: SeenErasure, owner_id: UUID
    ) -> None:
        async with session.begin():
            calls = await repository.lock_calls_of(session, contact_id)
            # Everyone else locks calls, then requests, then people. Another order could deadlock.
            await repository.lock_proposals(session, _ids(calls))
            contact = found(await repository.lock_contact(session, contact_id), "Contact")
            shown = await _preview(session, contact)
            if shown.seen != seen.seen:
                raise StaleVersion
            record(
                session,
                owner_id,
                "contact.erased",
                contact_id,
                **shown.model_dump(exclude={"seen"}),
            )
            await self.erase(session, calls, contact_id)

    async def erase(
        self, session: AsyncSession, calls: Sequence[Call], contact_id: UUID | None = None
    ) -> None:
        """Joins the transaction, which must hold the calls' locks."""
        await _require_idle(session, calls, contact_id)
        await repository.allow_erasing(session)
        fresh = [call for call in calls if call.erased_at is None]
        structured = [
            key for key in self.registry if self.registry[key].accepts is not FieldType.TEXT
        ]
        personal = {part for key in self.registry for part in self.registry[key].personal}
        # Once the words are gone, nobody can find out whether the person asked for no more calls.
        for unread_id, phone_hash in await repository.unread_contacts(session, _ids(fresh)):
            if await suppress(session, phone_hash, method="unread_call"):
                record(session, None, "contact.suppressed", unread_id)
        if contact_id:
            await repository.delete_chats_about(session, contact_id, _ids(calls))
        await repository.delete_words(session, _ids(fresh))
        await repository.delete_undecided(session, _ids(fresh))
        await repository.strip_decisions(session, _ids(fresh), structured, personal)
        for call in fresh:
            _empty(call)
        await session.flush()
        if contact_id:
            await repository.delete_contact(session, contact_id)
        # Last, so a failed query never costs a recording. If only the commit fails, the sound is
        # gone and the rest can be deleted again.
        await asyncio.to_thread(_unlink, self.data_dir, _ids(fresh))


def _empty(call: Call) -> None:
    """The interaction ID stays until the call is old, or Sarvam's list would restore the call."""
    call.state = _CLOSED.get(call.state, call.state)
    call.nonce_hash = call.transcription_id = call.recording_ms = None
    call.is_public_demo = False
    call.erased_at = datetime.now(UTC)
    if call.state is CallState.CANCELLED:
        call.cost_paise = 0


async def _require_idle(
    session: AsyncSession, calls: Sequence[Call], contact_id: UUID | None
) -> None:
    """A job that is running would write its result after we have deleted everything."""
    messages = await repository.lock_messages(session, _ids(calls), contact_id)
    subjects = [*_ids(calls), *(message.id for message in messages)]
    jobs = await repository.lock_jobs(session, subjects)
    now = datetime.now(UTC)
    if (
        any(call.state in _LIVE for call in calls)
        or any(repository.is_running(job, now) for job in jobs)
        or any(repository.is_sending(message) for message in messages)
    ):
        raise StillInUse


async def _preview(session: AsyncSession, contact: Contact) -> ErasurePreview:
    counts = dict((await repository.counts(session, contact))._mapping)
    records = [tuple(row) for row in await repository.versions(session, contact.id)]
    seen = hashlib.sha256(repr((counts, records)).encode()).hexdigest()
    return ErasurePreview(**counts, seen=seen)


def _ids(calls: Sequence[Call]) -> list[UUID]:
    return [call.id for call in calls]


def _unlink(data_dir: Path, calls: Sequence[UUID]) -> None:
    for call_id in calls:
        recording = recording_path(data_dir, call_id)
        for path in (recording, recording.with_suffix(".part")):
            path.unlink(missing_ok=True)
