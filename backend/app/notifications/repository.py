from collections import defaultdict
from collections.abc import Collection, Sequence
from uuid import UUID

from sqlalchemy import ColumnElement, and_, case, func, literal, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Approval
from app.contacts.models import ConsentPurpose, Contact, ContactKind
from app.contacts.repository import agreed_to, is_suppressed
from app.jobs.models import Job, JobStatus
from app.notifications.models import Notification, NotificationStatus
from app.notifications.schemas import NotificationDetail
from app.playbooks.spec import Recipient


async def owners(session: AsyncSession) -> Sequence[Contact]:
    statement = select(Contact).where(Contact.kind == ContactKind.OWNER).order_by(Contact.id)
    return (await session.scalars(statement)).all()


async def contact(session: AsyncSession, contact_id: UUID) -> Contact:
    return await session.get_one(Contact, contact_id)


async def lock_notification(session: AsyncSession, notification_id: UUID) -> Notification:
    return await session.get_one(Notification, notification_id, with_for_update=True)


async def refusals(session: AsyncSession, contact_ids: Collection[UUID]) -> dict[UUID, str]:
    """Those who must not get a message now, and our code for why."""
    reason = case(
        (is_suppressed, "suppressed"), (~agreed_to(ConsentPurpose.WHATSAPP), "no_consent")
    )
    statement = select(Contact.id, reason).where(Contact.id.in_(contact_ids), reason.is_not(None))
    return {contact_id: code for contact_id, code in await session.execute(statement)}


async def businesses_of(session: AsyncSession, provider_ids: Collection[str]) -> dict[str, UUID]:
    """Across businesses, like the two below."""
    statement = select(Notification.provider_message_id, Notification.business_id).where(
        Notification.provider_message_id.in_(provider_ids)
    )
    found = await session.execute(statement)
    return {provider_id: business_id for provider_id, business_id in found if provider_id}


async def any_sending(session: AsyncSession) -> bool:
    sending = select(Notification.id).where(Notification.status == NotificationStatus.SENDING)
    return bool(await session.scalar(select(sending.exists())))


async def businesses_with_unfinished(session: AsyncSession, kind: str) -> Sequence[UUID]:
    statement = select(Notification.business_id).where(
        Notification.status.in_([NotificationStatus.QUEUED, NotificationStatus.SENDING]),
        _job_has_ended(kind),
    )
    return (await session.scalars(statement.distinct())).all()


def _job_has_ended(kind: str) -> ColumnElement[bool]:
    return and_(
        Job.subject_id == Notification.id,
        Job.kind == kind,
        Job.status.in_([JobStatus.DONE, JobStatus.FAILED]),
    )


async def lock_by_provider_id(
    session: AsyncSession, ids: Collection[str]
) -> dict[str, Notification]:
    """A fixed order, so two webhooks about the same messages queue instead of deadlocking."""
    statement = (
        select(Notification)
        .where(Notification.provider_message_id.in_(ids))
        .order_by(Notification.id)
        .with_for_update()
    )
    found = await session.scalars(statement)
    return {item.provider_message_id: item for item in found if item.provider_message_id}


async def close_after_job(
    session: AsyncSession,
    kind: str,
    was: NotificationStatus,
    becomes: NotificationStatus,
    reason: str,
) -> Sequence[UUID]:
    """Messages whose job has ended without recording a result."""
    statement = (
        update(Notification)
        .where(Notification.status == was, _job_has_ended(kind))
        .values(status=becomes, reason=func.coalesce(Job.error, literal(reason)))
        .returning(Notification.id)
        .execution_options(synchronize_session=False)
    )
    return (await session.scalars(statement)).all()


async def by_proposal(
    session: AsyncSession, proposal_ids: Collection[UUID]
) -> dict[UUID, list[NotificationDetail]]:
    statement = (
        select(Approval.proposal_id, Notification, Contact.kind, Contact.name)
        .join(Approval, Approval.id == Notification.approval_id)
        .join(Contact, Contact.id == Notification.recipient_id)
        .where(Approval.proposal_id.in_(proposal_ids))
        # Owners first. IDs made in the same millisecond have no order of their own.
        .order_by(Contact.kind != ContactKind.OWNER, Notification.id)
    )
    messages = defaultdict(list)
    for proposal_id, item, kind, name in await session.execute(statement):
        messages[proposal_id].append(
            NotificationDetail(
                id=item.id,
                recipient=Recipient.OWNER if kind is ContactKind.OWNER else Recipient.CONTACT,
                recipient_name=name,
                template=item.template,
                status=item.status,
                reason=item.reason,
                text=item.body,
                created_at=item.created_at,
            )
        )
    return messages
