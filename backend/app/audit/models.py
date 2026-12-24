from uuid import UUID

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Entity, JsonObject


class AuditEvent(Entity, Base):
    """Append-only, enforced by a trigger. `actor_id` is null when the system acted."""

    __tablename__ = "audit_events"

    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    action: Mapped[str]
    entity_type: Mapped[str]
    entity_id: Mapped[UUID]
    detail: Mapped[JsonObject]
