from datetime import datetime, time
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.contacts import repository
from app.contacts.models import Consent, Contact
from app.contacts.schemas import ContactFilter, ContactRow
from app.core.config import Settings
from app.core.csv_import import ImportReport, drop_duplicates, import_report, read_csv
from app.core.errors import Conflict, found
from app.core.ids import new_id
from app.core.paging import AnyRow, Slice
from app.core.phone import SealedPhone, seal_phone
from app.core.schemas import IST
from app.core.transactions import add_first, begin_unique


async def list_contacts(session: AsyncSession, query: ContactFilter) -> Slice[AnyRow]:
    return await repository.contacts(session, query)


async def import_contacts(
    session: AsyncSession, settings: Settings, body: bytes, owner_id: UUID, *, dry_run: bool
) -> ImportReport:
    rows, invalid = read_csv(body, ContactRow)
    phones = {row.data.phone: seal_phone(row.data.phone, settings) for row in rows}
    async with begin_unique(session, Conflict("Contacts changed during the import. Try again.")):
        hashes = [phone.hash for phone in phones.values()]
        saved = await repository.known_phone_hashes(session, hashes)
        rows, repeated = drop_duplicates(rows, lambda row: {phones[row.phone].hash}, saved)
        if rows and not dry_run:
            new = [(row.data, _contact(row.data, phones[row.data.phone])) for row in rows]
            await add_first(session, *(contact for _, contact in new))
            session.add_all(consent for row, contact in new for consent in _consents(row, contact))
            record(session, owner_id, "contact.imported", new_id(), count=len(rows))
    return import_report(rows, [*invalid, *repeated], dry_run=dry_run)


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


async def suppress_contact(session: AsyncSession, contact_id: UUID, staff_id: UUID) -> None:
    """Stops calls and messages in every playbook. Repeating it changes nothing."""
    async with session.begin():
        contact = found(await repository.contact(session, contact_id), "Contact")
        if await repository.suppress(session, contact.phone_hash, method="staff"):
            record(session, staff_id, "contact.suppressed", contact_id)
