"""What WhatsApp reports about our messages. Replies are not read, so none can approve anything."""

import hashlib
import hmac
from typing import Annotated

from fastapi import Header, Query, Request
from pydantic import BaseModel, Field, SecretStr, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import SettingsDep
from app.core.errors import Conflict, Unauthenticated
from app.core.logging import log_event
from app.core.tenancy import across_businesses, acting_for
from app.identity.access import access_rule
from app.notifications import repository
from app.notifications.models import Notification, NotificationStatus

_REPORTED = {
    "sent": NotificationStatus.SENT,
    "failed": NotificationStatus.FAILED,
    "delivered": NotificationStatus.DELIVERED,
    # A message read at once is never reported as delivered.
    "read": NotificationStatus.DELIVERED,
}
# Events arrive in any order. The later status here wins, whichever comes first.
_ORDER = (NotificationStatus.SENT, NotificationStatus.FAILED, NotificationStatus.DELIVERED)


# These ignore unknown fields, unlike our own schemas: Meta adds fields without notice.
class _Problem(BaseModel):
    code: int = Field(ge=0)


class _Report(BaseModel):
    id: str
    status: str
    errors: list[_Problem] = []


class _Value(BaseModel):
    statuses: list[_Report] = []


class _Change(BaseModel):
    value: _Value


class _Entry(BaseModel):
    changes: list[_Change]


class _Event(BaseModel):
    entry: list[_Entry]


@access_rule
async def subscriber(
    settings: SettingsDep,
    mode: Annotated[str, Query(alias="hub.mode")] = "",
    token: Annotated[str, Query(alias="hub.verify_token")] = "",
) -> None:
    """Admits whoever knows the token entered in Meta's dashboard."""
    if mode != "subscribe" or not _matches(token, settings.whatsapp_verify_token):
        raise Unauthenticated("A valid verify token is required.")


@access_rule
async def signed_by_meta(
    request: Request,
    settings: SettingsDep,
    signature: Annotated[str, Header(alias="X-Hub-Signature-256")] = "",
) -> None:
    """The signature covers the exact bytes sent, so it is checked before any parsing."""
    secret = settings.whatsapp_app_secret
    if secret is None:
        raise Unauthenticated("WhatsApp is not connected.")
    key = secret.get_secret_value().encode()
    expected = hmac.new(key, await request.body(), hashlib.sha256).hexdigest()
    if not _matches(signature, SecretStr(f"sha256={expected}")):
        raise Unauthenticated("A valid signature is required.")


def _matches(given: str, expected: SecretStr | None) -> bool:
    return expected is not None and hmac.compare_digest(
        given.encode(), expected.get_secret_value().encode()
    )


async def receive(session: AsyncSession, body: bytes) -> None:
    try:
        event = _Event.model_validate_json(body)
    except ValidationError:
        # Refusing it would only make Meta send the same thing again for days.
        log_event("whatsapp.unreadable")
        return
    reports = [
        report
        for entry in event.entry
        for change in entry.changes
        for report in change.value.statuses
        if report.status in _REPORTED
    ]
    if not reports:
        return
    async with session.begin(), across_businesses(session):
        # Asked first: a message whose ID is saved in between is then found below.
        is_sending = await repository.any_sending(session)
        senders = await repository.businesses_of(session, {report.id for report in reports})
    for business_id in set(senders.values()):
        with acting_for(business_id):
            async with session.begin():
                ours = await repository.lock_by_provider_id(session, senders)
                for report in reports:
                    if message := ours.get(report.id):
                        _apply(message, report)
    if is_sending and any(report.id not in senders for report in reports):
        # WhatsApp can report a message before the worker has saved its ID. Meta tries again.
        raise Conflict("This message is not saved yet. Send the event again.")


def _apply(message: Notification, report: _Report) -> None:
    status = _REPORTED[report.status]
    if _ORDER.index(status) <= _ORDER.index(message.status):
        return
    message.status, message.reason = status, None
    if status is NotificationStatus.FAILED:
        code = f"whatsapp_{report.errors[0].code}" if report.errors else "whatsapp_failed"
        message.reason = code[:64]
    log_event("message.updated", message_id=message.id, status=status)
