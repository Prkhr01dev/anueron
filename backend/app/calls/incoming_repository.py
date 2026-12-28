from collections.abc import Collection, Sequence
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Call, PhoneLine
from app.contacts.models import Contact, ContactKind
from app.core.paging import AnyRow
from app.core.phone import SealedPhone
from app.playbooks.models import Playbook


async def lines(session: AsyncSession) -> Sequence[AnyRow]:
    statement = (
        select(
            PhoneLine.id,
            PhoneLine.phone_last4,
            PhoneLine.manager_phone_last4,
            PhoneLine.playbook_id,
            Playbook.name.label("playbook"),
        )
        .join(Playbook, Playbook.id == PhoneLine.playbook_id)
        .order_by(PhoneLine.id)
    )
    return (await session.execute(statement)).all()


async def business_of_call(session: AsyncSession, interaction_id: str) -> UUID | None:
    """Across businesses, like the two below."""
    return await session.scalar(
        select(Call.business_id).where(Call.interaction_id == interaction_id)
    )


async def business_of_line(session: AsyncSession, phone_hash: bytes) -> UUID | None:
    return await session.scalar(
        select(PhoneLine.business_id).where(PhoneLine.phone_hash == phone_hash)
    )


async def business_of_only_line(session: AsyncSession) -> UUID | None:
    owning = (await session.scalars(select(PhoneLine.business_id).limit(2))).all()
    return owning[0] if len(owning) == 1 else None


async def line(session: AsyncSession, phone_hash: bytes) -> PhoneLine | None:
    return await session.scalar(select(PhoneLine).where(PhoneLine.phone_hash == phone_hash))


async def only_line(session: AsyncSession) -> PhoneLine | None:
    answering = (await session.scalars(select(PhoneLine).limit(2))).all()
    return answering[0] if len(answering) == 1 else None


async def is_manager(session: AsyncSession, phone_hash: bytes) -> bool:
    statement = select(PhoneLine.id).where(PhoneLine.manager_phone_hash == phone_hash).limit(1)
    return await session.scalar(statement) is not None


async def set_manager(
    session: AsyncSession, line_id: UUID, phone: SealedPhone | None
) -> UUID | None:
    return await session.scalar(
        update(PhoneLine)
        .where(PhoneLine.id == line_id)
        .values(
            manager_phone_encrypted=phone.encrypted if phone else None,
            manager_phone_hash=phone.hash if phone else None,
            manager_phone_last4=phone.last4 if phone else None,
        )
        .returning(PhoneLine.id)
    )


async def set_playbook(session: AsyncSession, line_id: UUID, playbook_id: UUID) -> UUID | None:
    own = update(PhoneLine).where(PhoneLine.id == line_id)
    return await session.scalar(own.values(playbook_id=playbook_id).returning(PhoneLine.id))


async def save_line(session: AsyncSession, phone: SealedPhone, playbook_id: UUID) -> UUID | None:
    """None when the number answers for another business. An upsert would fail on its hidden row."""
    line = insert(PhoneLine).values(
        phone_hash=phone.hash, phone_last4=phone.last4, playbook_id=playbook_id
    )
    await session.execute(line.on_conflict_do_nothing(index_elements=[PhoneLine.phone_hash]))
    own = update(PhoneLine).where(PhoneLine.phone_hash == phone.hash)
    return await session.scalar(own.values(playbook_id=playbook_id).returning(PhoneLine.id))


async def remove_line(session: AsyncSession, line_id: UUID) -> UUID | None:
    return await session.scalar(
        delete(PhoneLine).where(PhoneLine.id == line_id).returning(PhoneLine.id)
    )


async def caller(session: AsyncSession, phone: SealedPhone) -> UUID:
    """The contact with this number, or a new one. It records no consent: a call gives none."""
    new = insert(Contact).values(
        kind=ContactKind.NEW,
        phone_encrypted=phone.encrypted,
        phone_hash=phone.hash,
        phone_last4=phone.last4,
    )
    known = [Contact.business_id, Contact.phone_hash]
    await session.execute(new.on_conflict_do_nothing(index_elements=known))
    return (await session.scalars(select(Contact.id).where(Contact.phone_hash == phone.hash))).one()


async def call_id_of(session: AsyncSession, interaction_id: str) -> UUID | None:
    return await session.scalar(select(Call.id).where(Call.interaction_id == interaction_id))


async def note_handover(session: AsyncSession, interaction_id: str, *, answered: bool) -> None:
    """Whether the manager took the call. A later try that worked replaces one that did not."""
    await session.execute(
        update(Call)
        .where(Call.interaction_id == interaction_id, Call.manager_answered.is_distinct_from(True))
        .values(manager_answered=answered)
    )


async def recorded(session: AsyncSession, interaction_ids: Collection[str]) -> Collection[str]:
    """Across businesses."""
    statement = select(Call.interaction_id).where(Call.interaction_id.in_(interaction_ids))
    return {found for found in await session.scalars(statement) if found}


async def add_call(session: AsyncSession, **values: object) -> Call | None:
    """None when another delivery has just saved the same call."""
    call = insert(Call).values(**values)
    return await session.scalar(
        call.on_conflict_do_nothing(index_elements=[Call.interaction_id]).returning(Call)
    )
