from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.contacts import repository
from app.contacts.models import ConsentPurpose
from app.contacts.schemas import ContactExport
from app.core.ids import new_id
from app.core.spreadsheets import Export, words

_COLUMNS = (
    *("Name", "Type", "Language", "Number ends in"),
    *("Agreed to AI calls", "Agreed to WhatsApp", "Do not contact"),
)


async def export_contacts(session: AsyncSession, query: ContactExport, staff_id: UUID) -> Export:
    async with session.begin():
        found = await repository.contacts_to_export(session, query)
        record(session, staff_id, "contact.exported", new_id(), count=len(found.items))
    return Export(
        name="contacts",
        about="Contacts from Anueron. Phone numbers are never written in full.",
        columns=_COLUMNS,
        rows=[
            (
                contact.name,
                words(contact.kind),
                contact.language,
                contact.phone_last4,
                _yes(ConsentPurpose.AI_CALL in contact.consents),
                _yes(ConsentPurpose.WHATSAPP in contact.consents),
                _yes(contact.is_suppressed),
            )
            for contact in found.items
        ],
        is_cut=found.next_before is not None,
    )


def _yes(answer: bool) -> str:
    return "Yes" if answer else "No"
