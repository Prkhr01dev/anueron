from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.actions.models import approved_decision, approved_foreign_key
from app.core.db import Base, Entity, enum_type


class NotificationStatus(StrEnum):
    QUEUED = "queued"
    PREVIEW = "preview"  # WhatsApp is not connected, so it is shown instead of sent
    SENDING = "sending"  # saved before the request, so a crash cannot cause a second message
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    UNKNOWN = "unknown"  # nobody knows if it went out; a person checks, nothing resends


PROBLEMS = (NotificationStatus.FAILED, NotificationStatus.UNKNOWN)


class Notification(Entity, Base):
    """Triggers keep the content fixed, and keep a message that left the queue from returning."""

    __tablename__ = "notifications"
    __table_args__ = (
        approved_foreign_key(),
        UniqueConstraint("approval_id", "recipient_id", "template"),
        CheckConstraint(
            "(status IN ('failed', 'unknown')) = (reason IS NOT NULL)", name="problem_has_reason"
        ),
        # Our own short code. The pattern keeps outside text, which may be personal, out.
        CheckConstraint("reason ~ '^[a-z0-9_]{1,64}$'", name="reason_is_code"),
        CheckConstraint(
            "status NOT IN ('sent', 'delivered') OR provider_message_id IS NOT NULL",
            name="sent_has_provider_id",
        ),
        CheckConstraint(
            "status NOT IN ('queued', 'preview', 'sending', 'unknown') "
            "OR provider_message_id IS NULL",
            name="unsent_has_no_provider_id",
        ),
        Index(
            "ix_notifications_problems",
            "approval_id",
            postgresql_where=text("status IN ('failed', 'unknown')"),
        ),
    )

    approval_id: Mapped[UUID]
    approval_decision: Mapped[str] = approved_decision()
    recipient_id: Mapped[UUID] = mapped_column(ForeignKey("contacts.id"), index=True)
    template: Mapped[str]
    language: Mapped[str]
    # What fills the template, and how the whole message reads. Both as approved.
    parameters: Mapped[list[str]] = mapped_column(ARRAY(Text))
    body: Mapped[str]
    status: Mapped[NotificationStatus] = mapped_column(enum_type(NotificationStatus))
    reason: Mapped[str | None]
    provider_message_id: Mapped[str | None] = mapped_column(unique=True)
