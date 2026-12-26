from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Call, CallSource, Utterance
from app.evidence.repository import Passage
from app.evidence.schemas import Quote
from app.opt_outs.models import OptOutLine


async def quotes(session: AsyncSession, call_ids: Collection[UUID]) -> Mapping[UUID, list[Quote]]:
    """By call, in the order they were said."""
    statement = (
        select(Utterance)
        .join(OptOutLine, OptOutLine.utterance_id == Utterance.id)
        .where(OptOutLine.call_id.in_(call_ids))
        .order_by(Utterance.seq)
    )
    said: defaultdict[UUID, list[Quote]] = defaultdict(list)
    for line in await session.scalars(statement):
        said[line.call_id].append(Quote.of(line))
    return said


async def passages(session: AsyncSession, call_id: UUID) -> list[Passage]:
    statement = (
        select(
            Utterance.call_id,
            Utterance.text,
            OptOutLine.quote,
            Utterance.start_ms,
            Utterance.end_ms,
        )
        .join(OptOutLine, OptOutLine.utterance_id == Utterance.id)
        .where(OptOutLine.call_id == call_id)
        .order_by(Utterance.seq)
    )
    return [Passage(*row) for row in await session.execute(statement)]


async def calls_with_opt_out(session: AsyncSession, contact_id: UUID) -> Sequence[Call]:
    """Newest first. In a browser call one of us played the contact, so those are left out."""
    statement = (
        select(Call)
        .where(
            Call.contact_id == contact_id,
            Call.source == CallSource.PHONE,
            exists().where(OptOutLine.call_id == Call.id),
        )
        .order_by(Call.id.desc())
    )
    return (await session.scalars(statement)).all()
