from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, LargeBinary, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Entity, JsonObject

# A reply shows no more of what somebody said. The privacy deletion looks for the same part.
LONGEST_QUOTE = 200


class AssistantMessage(Entity, Base):
    """One message and its reply, saved together or not at all.

    Every text holds `[P1]` where a phone number was typed. The numbers themselves are sealed.
    """

    __tablename__ = "assistant_messages"
    __table_args__ = (
        Index(None, "user_id", "chat_id", "id"),
        CheckConstraint(
            "cardinality(phones_encrypted) = cardinality(phones_hash)", name="phones_are_sealed"
        ),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    # Has no table of its own: a chat is its messages, and ends with the last of them.
    chat_id: Mapped[UUID]
    text: Mapped[str]
    file: Mapped[JsonObject | None]
    reply: Mapped[str]
    outline: Mapped[str]
    """The reply without what code filled in. Only this goes back to the model."""
    cards: Mapped[list[object]] = mapped_column(JSONB)
    suggestions: Mapped[list[str]] = mapped_column(ARRAY(Text))
    phones_encrypted: Mapped[list[bytes]] = mapped_column(ARRAY(LargeBinary))
    phones_hash: Mapped[list[bytes]] = mapped_column(ARRAY(LargeBinary))
    prompt_version: Mapped[str]
