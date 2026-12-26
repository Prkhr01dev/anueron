"""Creates the messages an approval announces. Nothing here knows any playbook."""

from collections.abc import Sequence
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Call
from app.contacts.models import Contact, ContactKind
from app.core.ids import new_id
from app.core.language import Language
from app.identity.repository import may_reach_people
from app.jobs.queue import enqueue
from app.notifications import repository
from app.notifications.models import Notification, NotificationStatus
from app.notifications.schemas import PlannedMessage
from app.notifications.templates import render
from app.playbooks.spec import PlaybookSpec, Recipient

SEND_WHATSAPP = "send_whatsapp"


async def announce(
    session: AsyncSession, call: Call, approval_id: UUID, event: str, approved: str, *, live: bool
) -> None:
    """Joins the approval's transaction, so no message exists for something that was not saved.

    Without the operator's permission, a business sees only what would have been sent.
    """
    live = live and await may_reach_people(session)
    spec = PlaybookSpec.model_validate(call.playbook_spec)
    parameters = _parameters(spec, approved)
    for contact, template in await _addressed(session, call, spec, event):
        language = _language(contact, spec)
        message = Notification(
            id=new_id(),
            approval_id=approval_id,
            recipient_id=contact.id,
            template=template,
            language=language,
            parameters=parameters,
            body=render(event, language, parameters),
            status=_first_status(live=live),
        )
        session.add(message)
        if live:
            await enqueue(session, SEND_WHATSAPP, message.id)


async def foresee(
    session: AsyncSession, call: Call, event: str, asked: str | None, *, live: bool
) -> list[PlannedMessage]:
    """What `announce` would do now. Saves nothing."""
    try:
        spec = PlaybookSpec.model_validate(call.playbook_spec)
    except ValidationError:
        return []  # In an older format, so it cannot be approved either.
    live = live and await may_reach_people(session)
    addressed = await _addressed(session, call, spec, event)
    ids = [contact.id for contact, _ in addressed]
    refusals = await repository.refusals(session, ids) if live and ids else {}
    return [
        PlannedMessage(
            recipient=Recipient.OWNER if contact.kind is ContactKind.OWNER else Recipient.CONTACT,
            recipient_name=contact.name,
            template=template,
            status=_first_status(live=live),
            reason=refusals.get(contact.id),
            text=render(event, _language(contact, spec), _parameters(spec, asked))
            if asked
            else None,
        )
        for contact, template in addressed
    ]


def _first_status(*, live: bool) -> NotificationStatus:
    return NotificationStatus.QUEUED if live else NotificationStatus.PREVIEW


def _parameters(spec: PlaybookSpec, approved: str) -> list[str]:
    """WhatsApp refuses line breaks and long runs of spaces in what fills a template."""
    return [" ".join(text.split()) for text in (spec.business_name, approved)]


async def _addressed(
    session: AsyncSession, call: Call, spec: PlaybookSpec, event: str
) -> list[tuple[Contact, str]]:
    """One message per person and template, even if two rules or roles name the same person."""
    found = {
        (contact.id, rule.template): contact
        for rule in spec.notify
        if rule.on == event
        for contact in await _recipients(session, call, rule.to)
    }
    return [(contact, template) for (_, template), contact in found.items()]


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
