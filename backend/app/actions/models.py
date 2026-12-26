from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Entity, JsonObject, enum_type


class ProposalStatus(StrEnum):
    NEEDS_REVIEW = "needs_review"
    READY = "ready"
    APPROVED = "approved"
    DECLINED = "declined"


class Decision(StrEnum):
    APPROVED = "approved"
    DECLINED = "declined"


class Proposal(Entity, Base):
    """Set the final status before inserting the approval, which then locks status and version.

    Triggers keep `original_payload` fixed and reject a new `payload` without a new `version`.
    """

    __tablename__ = "proposals"
    __table_args__ = (
        UniqueConstraint("id", "version", "status"),
        UniqueConstraint("call_id", "action"),
        Index(None, "status", "created_at"),
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint("version > 1 OR payload = original_payload", name="starts_as_original"),
    )

    call_id: Mapped[UUID] = mapped_column(ForeignKey("calls.id"))
    action: Mapped[str]
    original_payload: Mapped[JsonObject]
    payload: Mapped[JsonObject]
    version: Mapped[int] = mapped_column(default=1)
    status: Mapped[ProposalStatus] = mapped_column(enum_type(ProposalStatus))
    warnings: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)


class ProposalEdit(Entity, Base):
    """One saved change, from `from_version` to the next. Append-only, enforced by a trigger."""

    __tablename__ = "proposal_edits"
    __table_args__ = (
        UniqueConstraint("proposal_id", "from_version"),
        CheckConstraint("from_version > 0", name="from_version_positive"),
    )

    proposal_id: Mapped[UUID] = mapped_column(ForeignKey("proposals.id"))
    from_version: Mapped[int]
    before: Mapped[JsonObject]
    after: Mapped[JsonObject]
    edited_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)


class Approval(Entity, Base):
    """One decision by one person. Append-only, enforced by a trigger."""

    __tablename__ = "approvals"
    __table_args__ = (
        Index(None, "created_at"),
        # The decision must match the proposal's own status, at the version the person saw.
        ForeignKeyConstraint(
            ["proposal_id", "proposal_version", "decision"],
            ["proposals.id", "proposals.version", "proposals.status"],
        ),
        UniqueConstraint("id", "decision"),
        CheckConstraint(
            "(decision = 'approved') = (final_payload IS NOT NULL)", name="approved_has_payload"
        ),
        CheckConstraint(
            "decision = 'approved' OR coalesce(btrim(reason), '') <> ''",
            name="declined_has_reason",
        ),
    )

    proposal_id: Mapped[UUID] = mapped_column(unique=True)
    proposal_version: Mapped[int]
    decision: Mapped[Decision] = mapped_column(enum_type(Decision))
    decided_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    original_payload: Mapped[JsonObject]
    final_payload: Mapped[JsonObject | None]
    reason: Mapped[str | None]


def approved_decision() -> Mapped[str]:
    """A generated constant: a row holding it can only reference an approved decision."""
    return mapped_column(String(32), Computed("'approved'", persisted=True))


def approved_foreign_key() -> ForeignKeyConstraint:
    """For tables with `approval_id` and an `approval_decision` from `approved_decision`."""
    return ForeignKeyConstraint(
        ["approval_id", "approval_decision"], ["approvals.id", "approvals.decision"]
    )
