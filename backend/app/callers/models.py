from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKeyConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, BusinessOwned, enum_type


class Named(StrEnum):
    """In the order in which they are shown."""

    PERSON = "person"
    SHOP = "shop"


class SaidName(BusinessOwned, Base):
    """What a caller called themselves or their shop, and the line in which they said it.

    Only a claim: it is never written to the contact. It goes when the transcript goes. The shared
    key keeps it inside one call.
    """

    __tablename__ = "said_names"
    __table_args__ = (
        ForeignKeyConstraint(
            ["utterance_id", "call_id"],
            ["utterances.id", "utterances.call_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("char_length(name) BETWEEN 1 AND 80", name="name_length"),
    )

    call_id: Mapped[UUID] = mapped_column(primary_key=True)
    kind: Mapped[Named] = mapped_column(enum_type(Named), primary_key=True)
    utterance_id: Mapped[UUID] = mapped_column(index=True)
    name: Mapped[str]
