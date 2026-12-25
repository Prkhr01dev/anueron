"""Browser call testers, recordings and background jobs

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"

UTC = sa.DateTime(timezone=True)


def upgrade() -> None:
    _extend_calls()
    _create_jobs()


def downgrade() -> None:
    op.drop_table("jobs")
    op.drop_constraint("uq_calls_nonce_hash", "calls")
    # Dropping a column also drops its indexes, foreign key and checks.
    op.drop_column("calls", "transcription_id")
    op.drop_column("calls", "recording_ms")
    op.drop_column("calls", "tester_id")


def _extend_calls() -> None:
    op.add_column("calls", sa.Column("tester_id", sa.Uuid(), sa.ForeignKey("users.id"), index=True))
    op.add_column("calls", sa.Column("recording_ms", sa.Integer()))
    op.add_column("calls", sa.Column("transcription_id", sa.Text()))
    # No release has written a call yet, so no browser call lacks a tester.
    op.create_check_constraint(
        "only_browser_has_tester", "calls", "(source = 'browser') = (tester_id IS NOT NULL)"
    )
    op.create_check_constraint("recording_not_empty", "calls", "recording_ms > 0")
    op.create_unique_constraint(None, "calls", ["nonce_hash"])
    op.create_index(
        "uq_calls_one_live_per_tester",
        "calls",
        ["tester_id"],
        unique=True,
        postgresql_where=sa.text("state IN ('queued', 'in_progress')"),
    )


def _create_jobs() -> None:
    status = sa.Enum(
        "queued",
        "running",
        "done",
        "failed",
        name="job_status",
        native_enum=False,
        create_constraint=True,
        length=32,
    )
    op.create_table(
        "jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("subject_id", sa.Uuid(), nullable=False),
        sa.Column("status", status, nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("run_after", UTC, server_default=sa.func.now(), nullable=False),
        sa.Column("leased_until", UTC),
        sa.Column("error", sa.Text()),
        sa.Column("created_at", UTC, server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("subject_id", "kind"),
        sa.CheckConstraint("attempts >= 0", name="attempts_not_negative"),
        sa.CheckConstraint(
            "(status = 'running') = (leased_until IS NOT NULL)", name="only_running_has_lease"
        ),
        sa.CheckConstraint("status <> 'failed' OR error IS NOT NULL", name="failed_has_error"),
        sa.CheckConstraint("error ~ '^[a-z0-9_]{1,64}$'", name="error_is_code"),
    )
    op.create_index(
        "ix_jobs_claimable",
        "jobs",
        ["run_after"],
        postgresql_where=sa.text("status IN ('queued', 'running')"),
    )
