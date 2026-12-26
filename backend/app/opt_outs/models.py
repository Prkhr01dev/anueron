from uuid import UUID

from sqlalchemy import ForeignKeyConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, BusinessOwned


class OptOutLine(BusinessOwned, Base):
    """The words with which someone asked not to be called again. `calls.opt_out` is the answer.

    They go when the transcript goes. The shared key keeps them inside one call.
    """

    __tablename__ = "opt_out_lines"
    __table_args__ = (
        ForeignKeyConstraint(
            ["utterance_id", "call_id"],
            ["utterances.id", "utterances.call_id"],
            ondelete="CASCADE",
        ),
    )

    utterance_id: Mapped[UUID] = mapped_column(primary_key=True)
    call_id: Mapped[UUID] = mapped_column(index=True)
    # As the model gave it. If it is not in the line, the call is marked as unsure.
    quote: Mapped[str]
