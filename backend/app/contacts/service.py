from datetime import datetime, time
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.contacts import repository
from app.contacts.models import Consent, Contact, ContactKind
from app.contacts.schemas import ContactFilter, ContactRow, NewName
from app.core.config import Settings
from app.core.errors import Conflict, StaleVersion, found
from app.core.ids import new_id
from app.core.imports import CheckedRows, ImportReport, drop_duplicates, import_report
from app.core.paging import AnyRow, Slice
from app.core.phone import SealedPhone, normalise_phone, seal_phone
from app.core.quotas import require_room
from app.core.schemas import IST
from app.core.transactions import add_first, begin_unique

_CHANGED = "Someone else changed the contacts meanwhile, so nothing was imported. Try again."


async def list_contacts(session: AsyncSession, query: ContactFilter) -> Slice[AnyRow]:
    return await repository.contacts(session, query)


async def count_contacts(session: AsyncSession) -> dict[ContactKind, int]:
    return await repository.count_by_kind(session)


async def find_by_phone(session: AsyncSession, settings: Settings, number: str) -> Contact | None:
    """`number` as a person typed it. None when nobody has it, or when it is no phone number."""
    try:
        phone = seal_phone(normalise_phone(number), settings)
    except ValueError:
        return None
    return await repository.contact_by_phone(session, phone.hash)


async def import_contacts(
    session: AsyncSession,
    settings: Settings,
    sheet: CheckedRows[ContactRow],
    owner_id: UUID,
    *,
    dry_run: bool,
) -> ImportReport:
    phones = {row.data.phone: seal_phone(row.data.phone, settings) for row in sheet.valid}
    async with begin_unique(session, Conflict(_CHANGED)):
        hashes = [phone.hash for phone in phones.values()]
        saved = await repository.known_phone_hashes(session, hashes)
        rows, repeated = drop_duplicates(sheet.valid, lambda row: {phones[row.phone].hash}, saved)
        if rows and not dry_run:
            await require_room(session, Contact, len(rows))
            new = [(row.data, _contact(row.data, phones[row.data.phone])) for row in rows]
            await add_first(session, *(contact for _, contact in new))
            session.add_all(consent for row, contact in new for consent in _consents(row, contact))
            record(session, owner_id, "contact.imported", new_id(), count=len(rows))
    return import_report(rows, [*sheet.errors, *repeated], dry_run=dry_run)


def _contact(row: ContactRow, phone: SealedPhone) -> Contact:
    return Contact(
        kind=row.kind,
        name=row.name,
        language=row.language,
        phone_encrypted=phone.encrypted,
        phone_hash=phone.hash,
        phone_last4=phone.last4,
    )


def _consents(row: ContactRow, contact: Contact) -> list[Consent]:
    if row.consent_date is None:
        return []
    granted_at = datetime.combine(row.consent_date, time(), IST)
    return [
        Consent(
            contact_id=contact.id, purpose=purpose, method=row.consent_method, granted_at=granted_at
        )
        for purpose in row.purposes
    ]


async def set_name(
    session: AsyncSession, contact_id: UUID, wanted: NewName, staff_id: UUID
) -> AnyRow:
    """What staff call this person. It says nothing about consent. Repeating it changes nothing."""
    async with session.begin():
        contact = found(await repository.contact(session, contact_id, lock=True), "Contact")
        if contact.name != wanted.name:
            if contact.name != wanted.seen_name:
                raise StaleVersion
            contact.name = wanted.name
            record(session, staff_id, "contact.named", contact_id, has_name=wanted.name is not None)
    named = await repository.contacts(session, ContactFilter(id=[contact_id]))
    return found(next(iter(named.items), None), "Contact")


async def suppress_contact(session: AsyncSession, contact_id: UUID, staff_id: UUID) -> None:
    """Stops calls and messages from every business here. Repeating it changes nothing."""
    async with session.begin():
        contact = found(await repository.contact(session, contact_id), "Contact")
        if await repository.suppress(session, contact.phone_hash, method="staff"):
            record(session, staff_id, "contact.suppressed", contact_id)


async def suppress_caller(session: AsyncSession, contact_id: UUID, call_id: UUID) -> None:
    """The same, asked for by the person in a call. Joins the transaction."""
    contact = await repository.contact(session, contact_id)
    if contact and await repository.suppress(session, contact.phone_hash, method="call"):
        record(session, None, "contact.suppressed", contact_id, call_id=str(call_id))
