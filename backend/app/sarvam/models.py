from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Entity


class UsageEvent(Entity, Base):
    """One paid request to a model. Written before it is sent, so a crash cannot hide its cost."""

    __tablename__ = "usage_events"
    __table_args__ = (
        CheckConstraint("cost_paise >= 0", name="cost_not_negative"),
        CheckConstraint("input_tokens >= 0 AND output_tokens >= 0", name="tokens_not_negative"),
        CheckConstraint("latency_ms >= 0", name="latency_not_negative"),
        Index(None, "created_at"),
    )

    call_id: Mapped[UUID | None] = mapped_column(ForeignKey("calls.id"), index=True)
    model: Mapped[str]
    prompt_version: Mapped[str]
    # The worst case until the answer arrives, so the spend cap counts it; then the real cost.
    cost_paise: Mapped[int]
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]
    latency_ms: Mapped[int | None]
