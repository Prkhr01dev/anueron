from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Entity


class WebhookEvent(Entity, Base):
    """A delivery we acted on. Its content is personal, so only its key is kept."""

    __tablename__ = "webhook_events"

    event_key: Mapped[str] = mapped_column(unique=True)
    call_id: Mapped[UUID] = mapped_column(ForeignKey("calls.id"), index=True)
