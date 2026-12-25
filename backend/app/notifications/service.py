"""Creates the messages an approval announces. Nothing here knows any playbook."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Call
from app.contacts.models import Contact
from app.core.ids import new_id
from app.core.language import Language
from app.jobs.queue import enqueue
from app.notifications import repository
from app.notifications.models import Notification, NotificationStatus
from app.notifications.templates import render
from app.playbooks.spec import PlaybookSpec, Recipient

SEND_WHATSAPP = "send_whatsapp"


async def announce(
    session: AsyncSession, call: Call, approval_id: UUID, event: str, approved: str, *, live: bool
) -> None:
    """Joins the approval's transaction, so no message exists for something that was not saved."""
    spec = PlaybookSpec.model_validate(call.playbook_spec)
    # WhatsApp refuses line breaks and long runs of spaces in what fills a template.
    parameters = [" ".join(text.split()) for text in (spec.business_name, approved)]
    # One message per person and template, even if two rules or roles name the same person.
    messages = {
        (contact.id, rule.template): contact
        for rule in spec.notify
        if rule.on == event
        for contact in await _recipients(session, call, rule.to)
    }
    for (contact_id, template), contact in messages.items():
        language = _language(contact, spec)
        message = Notification(
            id=new_id(),
            approval_id=approval_id,
            recipient_id=contact_id,
            template=template,
            language=language,
            parameters=parameters,
            body=render(event, language, parameters),
            status=NotificationStatus.QUEUED if live else NotificationStatus.PREVIEW,
        )
        session.add(message)
        if live:
            await enqueue(session, SEND_WHATSAPP, message.id)


async def _recipients(
    session: AsyncSession, call: Call, roles: Sequence[Recipient]
) -> list[Contact]:
    people: list[Contact] = []
    if Recipient.OWNER in roles:
        people.extend(await repository.owners(session))
    # A browser test call has no contact, so there is nobody to tell.
    if Recipient.CONTACT in roles and call.contact_id:
        people.append(await repository.contact(session, call.contact_id))
    return people


def _language(contact: Contact, spec: PlaybookSpec) -> Language:
    return Language(contact.language) if contact.language else spec.languages[0]
