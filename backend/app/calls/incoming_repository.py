from collections.abc import Collection, Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Call, PhoneLine
from app.contacts.models import Contact, ContactKind
from app.core.paging import AnyRow
from app.core.phone import SealedPhone
from app.playbooks.models import Playbook, PlaybookVersion


async def lines(session: AsyncSession) -> Sequence[AnyRow]:
    statement = (
        select(
            PhoneLine.id,
            PhoneLine.phone_last4,
            PhoneLine.playbook_id,
            Playbook.name.label("playbook"),
        )
        .join(Playbook, Playbook.id == PhoneLine.playbook_id)
        .order_by(PhoneLine.id)
    )
    return (await session.execute(statement)).all()


async def playbook_of(session: AsyncSession, phone_hash: bytes) -> UUID | None:
    return await session.scalar(
        select(PhoneLine.playbook_id).where(PhoneLine.phone_hash == phone_hash)
    )


async def playbook_of_only_line(session: AsyncSession) -> UUID | None:
    answering = (await session.scalars(select(PhoneLine.playbook_id).limit(2))).all()
    return answering[0] if len(answering) == 1 else None


async def save_line(session: AsyncSession, phone: SealedPhone, playbook_id: UUID) -> UUID:
    line = insert(PhoneLine).values(
        phone_hash=phone.hash, phone_last4=phone.last4, playbook_id=playbook_id
    )
    saved = line.on_conflict_do_update(
        index_elements=[PhoneLine.phone_hash], set_={"playbook_id": playbook_id}
    )
    return (await session.scalars(saved.returning(PhoneLine.id))).one()


async def remove_line(session: AsyncSession, line_id: UUID) -> UUID | None:
    return await session.scalar(
        delete(PhoneLine).where(PhoneLine.id == line_id).returning(PhoneLine.id)
    )


async def newest_published(
    session: AsyncSession, playbook_id: UUID, at: datetime
) -> PlaybookVersion | None:
    """The version in force at that time, so a late webhook finds what the caller heard."""
    return await session.scalar(
        select(PlaybookVersion)
        .where(PlaybookVersion.playbook_id == playbook_id, PlaybookVersion.published_at <= at)
        .order_by(PlaybookVersion.version.desc())
        .limit(1)
    )


async def caller(session: AsyncSession, phone: SealedPhone) -> UUID:
    """The contact with this number, or a new one. It records no consent: a call gives none."""
    new = insert(Contact).values(
        kind=ContactKind.NEW,
        phone_encrypted=phone.encrypted,
        phone_hash=phone.hash,
        phone_last4=phone.last4,
    )
    await session.execute(new.on_conflict_do_nothing(index_elements=[Contact.phone_hash]))
    return (await session.scalars(select(Contact.id).where(Contact.phone_hash == phone.hash))).one()


async def call_id_of(session: AsyncSession, interaction_id: str) -> UUID | None:
    return await session.scalar(select(Call.id).where(Call.interaction_id == interaction_id))


async def recorded(session: AsyncSession, interaction_ids: Collection[str]) -> Collection[str]:
    statement = select(Call.interaction_id).where(Call.interaction_id.in_(interaction_ids))
    return {found for found in await session.scalars(statement) if found}


async def add_call(session: AsyncSession, **values: object) -> Call | None:
    """None when another delivery has just saved the same call."""
    call = insert(Call).values(**values)
    return await session.scalar(
        call.on_conflict_do_nothing(index_elements=[Call.interaction_id]).returning(Call)
    )
