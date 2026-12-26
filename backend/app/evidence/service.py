import asyncio
from collections.abc import Sequence
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls import repository as calls
from app.calls.recording import recording_path
from app.core.errors import found
from app.evidence import repository
from app.evidence.clips import clip_ranges, cut
from app.evidence.privacy import shown_to
from app.evidence.repository import Passage
from app.evidence.schemas import CheckedValue
from app.identity.schemas import CurrentUser


async def get_evidence(session: AsyncSession, value_id: UUID, user: CurrentUser) -> CheckedValue:
    saved = found(await repository.captured_value(session, value_id, user.role), "Value")
    value, quotes = shown_to(user.role, saved.value, saved.quotes)
    return saved.model_copy(update={"value": value, "quotes": quotes})


async def get_clip(
    session: AsyncSession, data_dir: Path, value_id: UUID, user: CurrentUser
) -> bytes:
    return await clip_of(session, data_dir, await repository.passages(session, value_id, user.role))


async def clip_of(session: AsyncSession, data_dir: Path, passages: Sequence[Passage]) -> bytes:
    """The seconds around these quotes, which all come from one call."""
    call = await calls.call(session, passages[0].call_id) if passages else None
    recording_ms = found(call.recording_ms if call else None, "Clip")
    ranges = clip_ranges(passages, recording_ms)
    path = recording_path(data_dir, passages[0].call_id)
    found(path if ranges and path.is_file() else None, "Clip")
    return await asyncio.to_thread(cut, path, ranges)
