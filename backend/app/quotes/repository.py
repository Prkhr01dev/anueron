from collections.abc import Collection, Mapping, Sequence
from uuid import UUID

from sqlalchemy import column, exists, func, literal, select
from sqlalchemy.dialects.postgresql import ARRAY, REAL
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Call, Utterance
from app.calls.selection import selected, visible_to
from app.core.paging import AnyRow
from app.core.roles import Role
from app.evidence.schemas import Quote
from app.quotes.models import IndexedExchange
from app.quotes.schemas import QuoteQuery

# Compared one by one: 10,000 took half a second on a laptop.
_MOST_COMPARED = 10_000


async def is_indexed(session: AsyncSession, call_id: UUID) -> bool:
    found = select(exists().where(IndexedExchange.call_id == call_id))
    return bool(await session.scalar(found))


async def nearest(
    session: AsyncSession, query: QuoteQuery, vector: Sequence[float], model: str, role: Role
) -> Sequence[AnyRow]:
    """The newest exchanges that the filters allow, ordered by meaning. Unit vectors, so the sum
    of products is the cosine similarity."""
    calls = select(Call.id).where(*selected(query), *visible_to(role))
    newest = (
        select(IndexedExchange)
        .where(IndexedExchange.model == model, IndexedExchange.call_id.in_(calls))
        .order_by(IndexedExchange.id.desc())
        .limit(_MOST_COMPARED)
        .subquery()
    )
    pairs = (
        func.unnest(newest.c.embedding, literal(vector, ARRAY(REAL)))
        .table_valued(column("saved", REAL), column("wanted", REAL))
        .render_derived()
    )
    similarity = select(func.sum(pairs.c.saved * pairs.c.wanted)).scalar_subquery()
    statement = (
        select(
            newest.c.id,
            newest.c.call_id,
            newest.c.first_seq,
            newest.c.last_seq,
            Call.playbook_spec["name"].astext.label("playbook"),
            Call.started_at,
            similarity.label("similarity"),
        )
        .join(Call, Call.id == newest.c.call_id)
        .order_by(similarity.desc(), newest.c.id.desc())
        .limit(query.limit)
    )
    return (await session.execute(statement)).all()


async def lines_of(
    session: AsyncSession, exchange_ids: Collection[UUID]
) -> Mapping[UUID, list[Quote]]:
    statement = (
        select(IndexedExchange.id, Utterance)
        .join(Utterance, Utterance.call_id == IndexedExchange.call_id)
        .where(
            IndexedExchange.id.in_(exchange_ids),
            Utterance.seq.between(IndexedExchange.first_seq, IndexedExchange.last_seq),
        )
        .order_by(Utterance.seq)
    )
    lines: dict[UUID, list[Quote]] = {exchange_id: [] for exchange_id in exchange_ids}
    for exchange_id, said in await session.execute(statement):
        lines[exchange_id].append(Quote.of(said))
    return lines
