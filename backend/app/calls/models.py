from datetime import datetime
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
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Entity, JsonObject, enum_type


class Direction(StrEnum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"


class CallSource(StrEnum):
    PHONE = "phone"
    BROWSER = "browser"


class CallState(StrEnum):
    QUEUED = "queued"
    CANCELLED = "cancelled"  # the gate refused it, so it was never dialled
    DIALING = "dialing"
    DIAL_UNKNOWN = "dial_unknown"  # the request timed out; never retry it
    IN_PROGRESS = "in_progress"
    PROCESSING = "processing"
    COMPLETED = "completed"
    ENDED_EARLY = "ended_early"
    NOT_REACHED = "not_reached"


class Speaker(StrEnum):
    AGENT = "agent"
    CONTACT = "contact"


class Run(Entity, Base):
    """A launched outbound batch. The row exists only because a person launched it."""

    __tablename__ = "runs"
    __table_args__ = (UniqueConstraint("id", "playbook_version_id"),)

    playbook_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("playbook_versions.id"), index=True
    )
    launched_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)


class Call(Entity, Base):
    __tablename__ = "calls"
    __table_args__ = (
        # A call in a run uses the version that was launched, not a later one.
        ForeignKeyConstraint(
            ["run_id", "playbook_version_id"], ["runs.id", "runs.playbook_version_id"]
        ),
        Index(
            "uq_calls_one_live_per_tester",
            "tester_id",
            unique=True,
            postgresql_where=text("state IN ('queued', 'in_progress')"),
        ),
        CheckConstraint(
            "(source = 'browser') = (tester_id IS NOT NULL)", name="only_browser_has_tester"
        ),
        CheckConstraint("run_id IS NULL OR direction = 'outbound'", name="run_is_outbound"),
        CheckConstraint(
            "direction = 'inbound' OR source = 'browser' "
            "OR (run_id IS NOT NULL AND contact_id IS NOT NULL)",
            name="outbound_phone_has_run_and_contact",
        ),
        CheckConstraint("cost_paise >= 0", name="cost_not_negative"),
        CheckConstraint("ended_at >= started_at", name="ended_after_started"),
        CheckConstraint("octet_length(nonce_hash) = 32", name="nonce_hash_length"),
        CheckConstraint("recording_ms > 0", name="recording_not_empty"),
    )

    playbook_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("playbook_versions.id"), index=True
    )
    # The exact spec used, because a draft can change after a test call. A trigger keeps it fixed.
    playbook_spec: Mapped[JsonObject]
    run_id: Mapped[UUID | None] = mapped_column(index=True)
    contact_id: Mapped[UUID | None] = mapped_column(ForeignKey("contacts.id"), index=True)
    tester_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    direction: Mapped[Direction] = mapped_column(enum_type(Direction))
    source: Mapped[CallSource] = mapped_column(enum_type(CallSource))
    state: Mapped[CallState] = mapped_column(enum_type(CallState))
    interaction_id: Mapped[str | None] = mapped_column(unique=True)
    nonce_hash: Mapped[bytes | None] = mapped_column(unique=True)
    # The worst case while the call is live, so the spend cap counts it; then the real cost.
    cost_paise: Mapped[int | None]
    recording_ms: Mapped[int | None]  # null: no recording is saved
    # Sarvam's paid batch. Kept so that a retry resumes it instead of paying for another.
    transcription_id: Mapped[str | None]
    # When dialling or the session began, so an unanswered call still belongs to a day.
    started_at: Mapped[datetime | None] = mapped_column(index=True)
    ended_at: Mapped[datetime | None]
    is_public_demo: Mapped[bool] = mapped_column(default=False)


class PhoneLine(Entity, Base):
    """One of our own numbers and the playbook that answers it. Its newest version is used."""

    __tablename__ = "phone_lines"
    __table_args__ = (
        CheckConstraint("octet_length(phone_hash) = 32", name="phone_hash_length"),
        CheckConstraint("phone_last4 ~ '^[0-9]{4}$'", name="phone_last4_digits"),
    )

    phone_hash: Mapped[bytes] = mapped_column(unique=True)
    phone_last4: Mapped[str]
    playbook_id: Mapped[UUID] = mapped_column(ForeignKey("playbooks.id"), index=True)


class Utterance(Entity, Base):
    __tablename__ = "utterances"
    __table_args__ = (
        UniqueConstraint("call_id", "seq"),
        # Target of the foreign key that keeps evidence inside one call.
        UniqueConstraint("id", "call_id"),
        CheckConstraint("seq >= 0", name="seq_not_negative"),
        CheckConstraint("start_ms >= 0 AND end_ms >= start_ms", name="valid_time_range"),
    )

    call_id: Mapped[UUID] = mapped_column(ForeignKey("calls.id"))
    seq: Mapped[int]
    speaker: Mapped[Speaker] = mapped_column(enum_type(Speaker))
    text: Mapped[str]
    start_ms: Mapped[int]
    end_ms: Mapped[int]
