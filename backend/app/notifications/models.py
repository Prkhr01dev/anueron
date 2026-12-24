from enum import StrEnum
from uuid import UUID

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.actions.models import approved_decision, approved_foreign_key
from app.core.db import Base, Entity, enum_type


class NotificationStatus(StrEnum):
    QUEUED = "queued"
    PREVIEW = "preview"  # no WhatsApp credentials, so it is shown instead of sent
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    UNKNOWN = "unknown"  # the request timed out; a person checks, nothing resends


class Notification(Entity, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        approved_foreign_key(),
        UniqueConstraint("approval_id", "recipient_id", "template"),
    )

    approval_id: Mapped[UUID]
    approval_decision: Mapped[str] = approved_decision()
    recipient_id: Mapped[UUID] = mapped_column(ForeignKey("contacts.id"), index=True)
    template: Mapped[str]
    status: Mapped[NotificationStatus] = mapped_column(enum_type(NotificationStatus))
    provider_message_id: Mapped[str | None] = mapped_column(unique=True)
