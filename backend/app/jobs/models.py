from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, Index, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Entity, enum_type


class JobStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"  # claimable again once its lease has passed
    DONE = "done"
    FAILED = "failed"


class Job(Entity, Base):
    """One piece of work per kind and subject. `subject_id` has no key, so any table can use it."""

    __tablename__ = "jobs"
    __table_args__ = (
        # Subject first, so the same index also finds every job of one subject.
        UniqueConstraint("subject_id", "kind"),
        Index(
            "ix_jobs_claimable",
            "run_after",
            postgresql_where=text("status IN ('queued', 'running')"),
        ),
        CheckConstraint("attempts >= 0", name="attempts_not_negative"),
        CheckConstraint(
            "(status = 'running') = (leased_until IS NOT NULL)", name="only_running_has_lease"
        ),
        CheckConstraint("status <> 'failed' OR error IS NOT NULL", name="failed_has_error"),
        # Our own short code. The pattern keeps outside text, which may be personal, out.
        CheckConstraint("error ~ '^[a-z0-9_]{1,64}$'", name="error_is_code"),
    )

    kind: Mapped[str]
    subject_id: Mapped[UUID]
    status: Mapped[JobStatus] = mapped_column(enum_type(JobStatus), default=JobStatus.QUEUED)
    attempts: Mapped[int] = mapped_column(default=0)
    run_after: Mapped[datetime] = mapped_column(server_default=func.now())
    leased_until: Mapped[datetime | None]
    last_run_at: Mapped[datetime | None]
    error: Mapped[str | None]
