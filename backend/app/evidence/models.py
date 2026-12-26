from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, BusinessOwned, Entity, enum_type


class ValueStatus(StrEnum):
    VERIFIED = "verified"
    NEEDS_REVIEW = "needs_review"
    NOT_STATED = "not_stated"
    REFUSED = "refused"


class ReviewReason(StrEnum):
    """Why a value needs a person. The first problem found is the one kept."""

    NOT_CHECKED = "not_checked"  # only these are still waiting for the verification step
    UNCLEAR = "unclear"
    NO_EVIDENCE = "no_evidence"
    QUOTE_NOT_FOUND = "quote_not_found"
    CONTACT_NOT_HEARD = "contact_not_heard"
    NOT_HEARD = "not_heard"
    NOT_ALLOWED = "not_allowed"
    CHANGED_LATER = "changed_later"
    NO_MATCH = "no_match"
    SEVERAL_MATCHES = "several_matches"
    UNIT_UNCLEAR = "unit_unclear"
    NOT_SURE = "not_sure"


class FieldValue(Entity, Base):
    """Written as needs_review with its evidence; the verification step then sets verified."""

    __tablename__ = "field_values"
    __table_args__ = (
        UniqueConstraint("call_id", "field_key", "item_index"),
        UniqueConstraint("id", "call_id"),
        # Together with the CHECK below: verified means a value_evidence row exists.
        ForeignKeyConstraint(
            ["id", "confirmed_by_utterance_id"],
            ["value_evidence.field_value_id", "value_evidence.utterance_id"],
            use_alter=True,
        ),
        CheckConstraint(
            "status <> 'verified' OR (value IS NOT NULL AND confirmed_by_utterance_id IS NOT NULL)",
            name="verified_has_evidence",
        ),
        CheckConstraint(
            "status NOT IN ('not_stated', 'refused') OR value IS NULL", name="blank_has_no_value"
        ),
        CheckConstraint(
            "review_reason IS NULL OR status = 'needs_review'", name="only_review_has_reason"
        ),
        CheckConstraint(
            "status <> 'verified' OR prism_score IS NOT NULL", name="verified_was_checked"
        ),
        CheckConstraint("item_index >= 0", name="item_index_not_negative"),
        CheckConstraint("prism_score BETWEEN 0 AND 1", name="prism_score_is_probability"),
        Index(
            "ix_field_values_needs_review",
            "call_id",
            postgresql_where=text("status = 'needs_review'"),
        ),
    )

    call_id: Mapped[UUID] = mapped_column(ForeignKey("calls.id"))
    field_key: Mapped[str]
    item_index: Mapped[int] = mapped_column(default=0)
    status: Mapped[ValueStatus] = mapped_column(enum_type(ValueStatus))
    review_reason: Mapped[ReviewReason | None] = mapped_column(enum_type(ReviewReason))
    value: Mapped[object | None] = mapped_column(JSONB(none_as_null=True))
    confirmed_by_utterance_id: Mapped[UUID | None]
    prism_score: Mapped[float | None]
    model: Mapped[str]
    prompt_version: Mapped[str]


class ValueEvidence(BusinessOwned, Base):
    """Both foreign keys share `call_id`, so evidence cannot come from another call."""

    __tablename__ = "value_evidence"
    __table_args__ = (
        ForeignKeyConstraint(
            ["field_value_id", "call_id"],
            ["field_values.id", "field_values.call_id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(["utterance_id", "call_id"], ["utterances.id", "utterances.call_id"]),
    )

    field_value_id: Mapped[UUID] = mapped_column(primary_key=True)
    utterance_id: Mapped[UUID] = mapped_column(primary_key=True, index=True)
    call_id: Mapped[UUID]
    # As the model gave it. The verification step checks that these words are in the utterance.
    quote: Mapped[str] = mapped_column(default="")
