from uuid import UUID

from app.core.schemas import Schema, UtcDatetime
from app.notifications.models import NotificationStatus
from app.playbooks.spec import Recipient


class NotificationDetail(Schema):
    id: UUID
    recipient: Recipient
    recipient_name: str | None
    template: str
    status: NotificationStatus
    reason: str | None
    """Our code for why it failed or is unknown."""
    text: str
    created_at: UtcDatetime


class PlannedMessage(Schema):
    """What an approval would do now, if nothing changes until then."""

    recipient: Recipient
    recipient_name: str | None
    template: str
    status: NotificationStatus
    """`queued` when it would go out, `preview` when it would only be shown here."""
    reason: str | None
    """Why it would then fail, such as `no_consent`, in the codes of a failed message."""
    text: str | None
    """Absent while the request is incomplete."""
