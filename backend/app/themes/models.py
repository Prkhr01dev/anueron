from datetime import date, datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, BusinessOwned, Entity


class AnswerGrouping(Entity, Base):
    """One day's open answers to one question. Its ID stands for exactly these answers and prompt,
    so the same work is never asked for twice."""

    __tablename__ = "answer_groupings"
    __table_args__ = (Index(None, "day", "playbook_id", "field_key"),)

    playbook_id: Mapped[UUID] = mapped_column(ForeignKey("playbooks.id"), index=True)
    field_key: Mapped[str]
    question: Mapped[str]
    day: Mapped[date]
    model: Mapped[str]
    prompt_version: Mapped[str]
    grouped_at: Mapped[datetime | None]  # null until the model has answered


class Theme(Entity, Base):
    __tablename__ = "themes"
    __table_args__ = (
        # Target of the foreign key that keeps an answer's theme inside its own grouping.
        UniqueConstraint("id", "grouping_id"),
        # The model never writes a number, not even inside a label.
        CheckConstraint(r"label !~ '\d' AND char_length(label) <= 80", name="label_is_plain"),
    )

    grouping_id: Mapped[UUID] = mapped_column(
        ForeignKey("answer_groupings.id", ondelete="CASCADE"), index=True
    )
    label: Mapped[str]


class GroupedAnswer(BusinessOwned, Base):
    """One answer, and the one theme it belongs to, if any."""

    __tablename__ = "grouped_answers"
    __table_args__ = (
        ForeignKeyConstraint(["theme_id", "grouping_id"], ["themes.id", "themes.grouping_id"]),
    )

    grouping_id: Mapped[UUID] = mapped_column(
        ForeignKey("answer_groupings.id", ondelete="CASCADE"), primary_key=True
    )
    field_value_id: Mapped[UUID] = mapped_column(
        ForeignKey("field_values.id"), primary_key=True, index=True
    )
    theme_id: Mapped[UUID | None]
