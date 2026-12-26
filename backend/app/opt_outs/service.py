"""What staff see of a "do not call me again" that was said in a call."""

from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Call, CallSource, OptOut
from app.contacts.repository import contact
from app.core.errors import found
from app.evidence.service import clip_of
from app.opt_outs import repository
from app.opt_outs.schemas import CallOptOut, ContactOptOut, OptOutEffect


async def opt_out_of(session: AsyncSession, call: Call) -> CallOptOut | None:
    said = (await repository.quotes(session, [call.id])).get(call.id)
    if not said:
        return None
    return CallOptOut(is_certain=call.opt_out is OptOut.ASKED, quotes=said, effect=effect_of(call))


def effect_of(call: Call) -> OptOutEffect:
    if call.source is CallSource.BROWSER:
        return OptOutEffect.TEST_CALL
    return OptOutEffect.STOPPED if call.contact_id else OptOutEffect.NUMBER_UNKNOWN


async def opt_outs_of_contact(session: AsyncSession, contact_id: UUID) -> list[ContactOptOut]:
    found(await contact(session, contact_id), "Contact")
    calls = await repository.calls_with_opt_out(session, contact_id)
    said = await repository.quotes(session, [call.id for call in calls])
    return [
        ContactOptOut(
            call_id=call.id,
            started_at=call.started_at,
            is_certain=call.opt_out is OptOut.ASKED,
            quotes=said[call.id],
        )
        for call in calls
    ]


async def get_clip(session: AsyncSession, data_dir: Path, call_id: UUID) -> bytes:
    return await clip_of(session, data_dir, await repository.passages(session, call_id))
