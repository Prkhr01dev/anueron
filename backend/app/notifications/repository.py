from collections import defaultdict
from collections.abc import Collection, Sequence
from uuid import UUID

from sqlalchemy import exists, func, literal, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Approval
from app.contacts.models import Consent, ConsentPurpose, Contact, ContactKind, Suppression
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


async def has_consent(session: AsyncSession, contact_id: UUID) -> bool:
    given = exists().where(
        Consent.contact_id == contact_id,
        Consent.purpose == ConsentPurpose.WHATSAPP,
        Consent.granted_at <= func.now(),
        Consent.withdrawn_at.is_(None),
    )
    return bool(await session.scalar(select(given)))


async def is_suppressed(session: AsyncSession, phone_hash: bytes) -> bool:
    return bool(await session.scalar(select(exists().where(Suppression.phone_hash == phone_hash))))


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


async def any_sending(session: AsyncSession) -> bool:
    sending = exists().where(Notification.status == NotificationStatus.SENDING)
    return bool(await session.scalar(select(sending)))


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
        .where(
            Notification.status == was,
            Job.subject_id == Notification.id,
            Job.kind == kind,
            Job.status.in_([JobStatus.DONE, JobStatus.FAILED]),
        )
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
