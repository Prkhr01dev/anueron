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
