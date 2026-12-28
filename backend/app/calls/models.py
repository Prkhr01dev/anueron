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


# A person in one of these has a call that has not ended, or that may still have rung.
OPEN_STATES = (
    CallState.QUEUED,
    CallState.DIALING,
    CallState.DIAL_UNKNOWN,
    CallState.IN_PROGRESS,
)


class NotCalled(StrEnum):
    """Why a call in a run was never made."""

    STOPPED = "stopped"
    SUPPRESSED = "suppressed"
    NO_CONSENT = "no_consent"
    ALREADY_REACHED = "already_reached"
    TOO_MANY_ATTEMPTS = "too_many_attempts"
    CALLS_OFF = "calls_off"
    NOT_DECLARED = "not_declared"
    NOT_SET_UP = "not_set_up"
    NOT_ALLOWED = "not_allowed"
    SPEND_CAP = "spend_cap"
    OUT_OF_CREDITS = "out_of_credits"
    REFUSED_BY_PROVIDER = "refused_by_provider"
    WORKER_STOPPED = "worker_stopped"
    EARLIER_CALL_UNREAD = "earlier_call_unread"


class OptOut(StrEnum):
    """Whether the contact asked in a call not to be called again."""

    NONE = "none"
    UNSURE = "unsure"  # counts as asked, and a person should listen
    ASKED = "asked"


class Speaker(StrEnum):
    AGENT = "agent"
    CONTACT = "contact"


class Run(Entity, Base):
    """A launched outbound batch. The row exists only because a person launched it.

    A trigger keeps everything but the stop as it was launched, and a stopped run stopped.
    """

    __tablename__ = "runs"
    __table_args__ = (
        UniqueConstraint("id", "playbook_version_id"),
        CheckConstraint("char_length(message) BETWEEN 1 AND 300", name="message_length"),
        CheckConstraint(
            "(stopped_at IS NULL) = (stopped_by IS NULL)", name="stopped_at_and_by_together"
        ),
    )

    playbook_version_id: Mapped[UUID] = mapped_column(
        ForeignKey("playbook_versions.id"), index=True
    )
    launched_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    # How its people are called. Fixed, so a run launched for the browser never starts to dial.
    source: Mapped[CallSource] = mapped_column(enum_type(CallSource))
    message: Mapped[str | None]
    stopped_at: Mapped[datetime | None]
    stopped_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True)


class RunPerson(Entity, Base):
    """Someone the owner saw in the plan and launched. A run can call nobody else."""

    __tablename__ = "run_people"
    __table_args__ = (UniqueConstraint("run_id", "contact_id"),)

    run_id: Mapped[UUID] = mapped_column(ForeignKey("runs.id"))
    contact_id: Mapped[UUID] = mapped_column(ForeignKey("contacts.id"), index=True)


class Call(Entity, Base):
    __tablename__ = "calls"
    __table_args__ = (
        # A call in a run uses the version that was launched, not a later one.
        ForeignKeyConstraint(
            ["run_id", "playbook_version_id"], ["runs.id", "runs.playbook_version_id"]
        ),
        ForeignKeyConstraint(
            ["run_id", "contact_id"], ["run_people.run_id", "run_people.contact_id"]
        ),
        # Nobody's phone rings for two runs at once, whatever the code above does.
        Index(
            "uq_calls_one_open_per_person",
            "contact_id",
            unique=True,
            postgresql_where=text(
                "run_id IS NOT NULL "
                "AND state IN ('queued', 'dialing', 'dial_unknown', 'in_progress')"
            ),
        ),
        # With the limit on `attempt`, at most two calls to one person in one run (SECURITY C3).
        Index(
            "uq_calls_attempt",
            "run_id",
            "contact_id",
            "attempt",
            unique=True,
            postgresql_where=text("state <> 'cancelled'"),
        ),
        CheckConstraint("attempt BETWEEN 1 AND 2", name="attempt_limit"),
        CheckConstraint(
            "num_nulls(run_id, attempt) IN (0, 2) "
            "AND (run_id IS NULL OR contact_id IS NOT NULL OR erased_at IS NOT NULL)",
            name="run_call_has_person_and_attempt",
        ),
        CheckConstraint("refusal IS NULL OR state = 'cancelled'", name="only_cancelled_is_refused"),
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
            "OR (run_id IS NOT NULL AND contact_id IS NOT NULL) "
            "OR (run_id IS NOT NULL AND erased_at IS NOT NULL)",
            name="outbound_phone_has_run_and_contact",
        ),
        CheckConstraint(
            "erased_at IS NULL OR (recording_ms IS NULL AND NOT is_public_demo)",
            name="erased_is_private_and_silent",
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
    attempt: Mapped[int | None]
    direction: Mapped[Direction] = mapped_column(enum_type(Direction))
    source: Mapped[CallSource] = mapped_column(enum_type(CallSource))
    state: Mapped[CallState] = mapped_column(enum_type(CallState))
    refusal: Mapped[NotCalled | None] = mapped_column(enum_type(NotCalled))
    interaction_id: Mapped[str | None] = mapped_column(unique=True)
    # Sarvam's name for one dialling, known once it accepts the request.
    provider_attempt_id: Mapped[str | None]
    nonce_hash: Mapped[bytes | None] = mapped_column(unique=True)
    # The worst case until the call has ended, so the spend cap counts it; then the real cost.
    cost_paise: Mapped[int | None]
    recording_ms: Mapped[int | None]  # null: no recording is saved
    # Sarvam's paid batch. Kept so that a retry resumes it instead of paying for another.
    transcription_id: Mapped[str | None]
    # When dialling or the session began, so an unanswered call still belongs to a day.
    started_at: Mapped[datetime | None] = mapped_column(index=True)
    ended_at: Mapped[datetime | None]
    # Null until someone has looked for it. Until then the gate keeps the person's phone silent.
    opt_out: Mapped[OptOut | None] = mapped_column(enum_type(OptOut))
    # Null: the agent did not hand the call over, or Sarvam has not said yet.
    manager_answered: Mapped[bool | None]
    is_public_demo: Mapped[bool] = mapped_column(default=False)
    # When its words were deleted. The row stays: its cost counts, and decisions point at it.
    erased_at: Mapped[datetime | None]


class PhoneLine(Entity, Base):
    """One of our own numbers and the playbook that answers it. Its newest version is used.

    A number rings in one place, so it belongs to one business only.
    """

    __tablename__ = "phone_lines"
    __table_args__ = (
        CheckConstraint("octet_length(phone_hash) = 32", name="phone_hash_length"),
        CheckConstraint("phone_last4 ~ '^[0-9]{4}$'", name="phone_last4_digits"),
        CheckConstraint(
            "num_nulls(manager_phone_encrypted, manager_phone_hash, manager_phone_last4) IN (0, 3)",
            name="manager_phone_whole",
        ),
        CheckConstraint("manager_phone_hash <> phone_hash", name="manager_is_not_the_line"),
        CheckConstraint("octet_length(manager_phone_hash) = 32", name="manager_phone_hash_length"),
        CheckConstraint("manager_phone_last4 ~ '^[0-9]{4}$'", name="manager_phone_last4_digits"),
    )

    phone_hash: Mapped[bytes] = mapped_column(unique=True)
    phone_last4: Mapped[str]
    playbook_id: Mapped[UUID] = mapped_column(ForeignKey("playbooks.id"), index=True)
    # Who takes a call when the caller asks for a person. Null: the agent promises a call back.
    manager_phone_encrypted: Mapped[bytes | None]
    manager_phone_hash: Mapped[bytes | None]
    manager_phone_last4: Mapped[str | None]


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
