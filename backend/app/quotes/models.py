from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY, REAL
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Entity

DIMENSIONS = 768


class IndexedExchange(Entity, Base):
    """What the agent asked and what the contact replied, as a vector for search by meaning.

    It names its lines by their place in the call and keeps no copy of the words. `real[]` instead
    of pgvector's type, so that any PostgreSQL will do: pgvector can convert it in place later.
    """

    __tablename__ = "exchanges"
    __table_args__ = (
        UniqueConstraint("call_id", "first_seq"),
        CheckConstraint("first_seq >= 0 AND last_seq >= first_seq", name="valid_lines"),
        CheckConstraint(f"cardinality(embedding) = {DIMENSIONS}", name="embedding_size"),
    )

    call_id: Mapped[UUID] = mapped_column(ForeignKey("calls.id"))
    first_seq: Mapped[int]
    last_seq: Mapped[int]
    embedding: Mapped[list[float]] = mapped_column(ARRAY(REAL))
    # Vectors from two models cannot be compared, so a search uses only its own model's.
    model: Mapped[str]
