from collections.abc import Iterable, Sequence
from datetime import date as Day
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, Select, and_, exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.calls.models import Call, Direction
from app.calls.selection import between
from app.contacts.models import Consent, ConsentPurpose, Contact, ContactKind, Suppression
from app.contacts.schemas import ContactCriteria, ContactExport, ContactFilter
from app.core.paging import AnyRow, Slice, newest, paginate
from app.core.search import mentions
from app.core.spreadsheets import MAX_EXPORTED, chosen

is_suppressed = exists().where(Suppression.phone_hash == Contact.phone_hash)


def agreed_to(purpose: ConsentPurpose) -> ColumnElement[bool]:
    return exists().where(
        Consent.contact_id == Contact.id,
        Consent.purpose == purpose,
        Consent.granted_at <= func.now(),
        Consent.withdrawn_at.is_(None),
    )


def matching(kind: ContactKind | None, q: str | None) -> list[ColumnElement[bool]]:
    """Shared with runs, so "these contacts" are the ones the list shows."""
    conditions = [*mentions(q, Contact.name, Contact.phone_last4)]
    if kind:
        conditions.append(Contact.kind == kind)
    return conditions


may_be_called = and_(~is_suppressed, agreed_to(ConsentPurpose.AI_CALL))


def first_called(first: Day | None, last: Day | None) -> ColumnElement[bool]:
    """Their first call to us was on these days, whatever became of it."""
    earlier = aliased(Call)
    before = exists().where(
        earlier.contact_id == Call.contact_id,
        earlier.direction == Direction.INBOUND,
        earlier.started_at < Call.started_at,
    )
    return exists().where(
        Call.contact_id == Contact.id,
        Call.direction == Direction.INBOUND,
        *between(Call.started_at, first, last),
        ~before,
    )


def stopped(first: Day | None, last: Day | None) -> ColumnElement[bool]:
    """In this business. When another one stopped the number is not ours to know."""
    return exists().where(
        Suppression.phone_hash == Contact.phone_hash,
        Suppression.business_id == Contact.business_id,
        *between(Suppression.created_at, first, last),
    )


async def contacts(session: AsyncSession, query: ContactFilter) -> Slice[AnyRow]:
    statement = _matching(query)
    if query.id:
        statement = statement.where(Contact.id.in_(query.id))
    return await paginate(session, statement, Contact.id, query)


async def contacts_to_export(session: AsyncSession, query: ContactExport) -> Slice[AnyRow]:
    statement = chosen(_matching(query), Contact.id, query)
    return await newest(session, statement, Contact.id, MAX_EXPORTED)


def _matching(query: ContactCriteria) -> Select[*tuple[Any, ...]]:
    purposes = (
        select(Consent.purpose)
        .where(Consent.contact_id == Contact.id, Consent.withdrawn_at.is_(None))
        .order_by(Consent.purpose)
        .scalar_subquery()
    )
    statement = select(
        Contact.id,
        Contact.kind,
        Contact.name,
        Contact.language,
        Contact.phone_last4,
        func.array(purposes).label("consents"),
        is_suppressed.label("is_suppressed"),
    ).where(*matching(query.kind, query.q))
    if query.is_suppressed is not None:
        statement = statement.where(is_suppressed == query.is_suppressed)
    if query.first_call_from or query.first_call_to:
        statement = statement.where(first_called(query.first_call_from, query.first_call_to))
    if query.stopped_from or query.stopped_to:
        statement = statement.where(stopped(query.stopped_from, query.stopped_to))
    return statement


async def contact(session: AsyncSession, contact_id: UUID, *, lock: bool = False) -> Contact | None:
    return await session.get(Contact, contact_id, with_for_update=lock)


async def contact_by_phone(session: AsyncSession, phone_hash: bytes) -> Contact | None:
    return await session.scalar(select(Contact).where(Contact.phone_hash == phone_hash))


async def count_by_kind(session: AsyncSession) -> dict[ContactKind, int]:
    statement = select(Contact.kind, func.count()).group_by(Contact.kind)
    counts = {kind: count for kind, count in await session.execute(statement)}
    return {kind: counts.get(kind, 0) for kind in ContactKind}


async def known_phone_hashes(session: AsyncSession, hashes: Iterable[bytes]) -> Sequence[bytes]:
    statement = select(Contact.phone_hash).where(Contact.phone_hash.in_(hashes))
    return (await session.scalars(statement)).all()


async def suppress(session: AsyncSession, phone_hash: bytes, method: str) -> bool:
    """False when the number was already suppressed."""
    statement = (
        insert(Suppression)
        .values(phone_hash=phone_hash, method=method)
        .on_conflict_do_nothing()
        .returning(Suppression.id)
    )
    return await session.scalar(statement) is not None
