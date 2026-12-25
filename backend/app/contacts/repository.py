from collections.abc import Iterable, Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.contacts.models import Consent, Contact, Suppression
from app.contacts.schemas import ContactFilter
from app.core.paging import AnyRow, Slice, paginate
from app.core.search import mentions


async def contacts(session: AsyncSession, query: ContactFilter) -> Slice[AnyRow]:
    purposes = (
        select(Consent.purpose)
        .where(Consent.contact_id == Contact.id, Consent.withdrawn_at.is_(None))
        .order_by(Consent.purpose)
        .scalar_subquery()
    )
    suppressed = select(Suppression).where(Suppression.phone_hash == Contact.phone_hash).exists()
    statement = select(
        Contact.id,
        Contact.kind,
        Contact.name,
        Contact.language,
        Contact.phone_last4,
        func.array(purposes).label("consents"),
        suppressed.label("is_suppressed"),
    ).where(*mentions(query.q, Contact.name, Contact.phone_last4))
    if query.kind:
        statement = statement.where(Contact.kind == query.kind)
    if query.is_suppressed is not None:
        statement = statement.where(suppressed == query.is_suppressed)
    return await paginate(session, statement, Contact.id, query)


async def contact(session: AsyncSession, contact_id: UUID) -> Contact | None:
    return await session.get(Contact, contact_id)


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
