"""Sends one queued message, at most once unless WhatsApp clearly refused it for now."""

from collections.abc import Mapping, Sequence
from functools import partial
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.deps import SessionFactory
from app.core.external import ExternalFailure, TryAgainLater, UnclearResult
from app.core.language import Language
from app.core.logging import log_event
from app.core.phone import open_phone
from app.identity.repository import may_reach_people
from app.jobs.runner import JobKind
from app.notifications import repository
from app.notifications.models import Notification, NotificationStatus
from app.notifications.service import SEND_WHATSAPP
from app.notifications.templates import LANGUAGE_CODES
from app.notifications.whatsapp import WhatsApp


def message_jobs(
    sessions: SessionFactory, settings: Settings, whatsapp: WhatsApp | None
) -> Mapping[str, JobKind]:
    return {SEND_WHATSAPP: JobKind(partial(send, sessions, settings, whatsapp), attempts=4)}


async def send(
    sessions: SessionFactory, settings: Settings, whatsapp: WhatsApp | None, message_id: UUID
) -> None:
    async with sessions() as session, session.begin():
        message = await repository.lock_notification(session, message_id)
        if message.status is NotificationStatus.SENDING:
            # An earlier run stopped between the request and its answer.
            _close(message, NotificationStatus.UNKNOWN, "worker_stopped")
            return
        if message.status is not NotificationStatus.QUEUED:
            return
        recipient = await repository.contact(session, message.recipient_id)
        if whatsapp is None:
            _close(message, NotificationStatus.FAILED, "messages_off")
            return
        refusals = await repository.refusals(session, [recipient.id])
        if refusal := refusals.get(recipient.id):
            _close(message, NotificationStatus.FAILED, refusal)
            return
        if not await may_reach_people(session):
            _close(message, NotificationStatus.FAILED, "not_allowed")
            return
        phone = open_phone(recipient.phone_encrypted, recipient.phone_hash, settings)
        message.status = NotificationStatus.SENDING
    try:
        provider_id = await whatsapp.send_template(
            phone,
            message.template,
            LANGUAGE_CODES[Language(message.language)],
            message.parameters,
        )
    except TryAgainLater:
        await _save(sessions, message_id, NotificationStatus.QUEUED)
        raise
    except UnclearResult as failure:
        await _save(sessions, message_id, NotificationStatus.UNKNOWN, reason=failure.code)
    except ExternalFailure as failure:
        await _save(sessions, message_id, NotificationStatus.FAILED, reason=failure.code)
    else:
        await _save(sessions, message_id, NotificationStatus.SENT, provider_message_id=provider_id)


async def businesses_to_settle(session: AsyncSession) -> Sequence[UUID]:
    """Across businesses."""
    return await repository.businesses_with_unfinished(session, SEND_WHATSAPP)


async def settle_unfinished(session: AsyncSession) -> None:
    """Closes messages whose job gave up, so none looks as if it were still on its way."""
    for was, becomes in (
        (NotificationStatus.QUEUED, NotificationStatus.FAILED),
        (NotificationStatus.SENDING, NotificationStatus.UNKNOWN),
    ):
        for message_id in await repository.close_after_job(
            session, SEND_WHATSAPP, was, becomes, "worker_stopped"
        ):
            log_event("message.closed", message_id=message_id, status=becomes)


def _close(message: Notification, status: NotificationStatus, reason: str) -> None:
    message.status, message.reason = status, reason
    log_event("message.closed", message_id=message.id, status=status, reason=reason)


async def _save(
    sessions: SessionFactory, message_id: UUID, status: NotificationStatus, **result: str
) -> None:
    async with sessions() as session, session.begin():
        message = await repository.lock_notification(session, message_id)
        message.status = status
        for name, value in result.items():
            setattr(message, name, value)
    log_event("message.updated", message_id=message_id, status=status)
