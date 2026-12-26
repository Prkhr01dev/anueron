"""Runs: whom they call, what the agent says, and stopping them

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op

from migrations.tenancy import LOOKUP, give_to_business, keep_within_business

revision = "0008"
down_revision = "0007"

UTC = sa.DateTime(timezone=True)
# To find whose call a webhook is about, and how many phones ring for everyone together.
ALSO_READ = "SELECT (id, direction, provider_attempt_id)"
REFUSALS = (
    "stopped",
    "suppressed",
    "no_consent",
    "already_reached",
    "too_many_attempts",
    "calls_off",
    "not_declared",
    "not_set_up",
    "not_allowed",
    "spend_cap",
    "out_of_credits",
    "refused_by_provider",
    "worker_stopped",
)
# Reuses the function from 0001. A run changes once, when it is stopped.
LAUNCHED_RUN_IS_FIXED = """
CREATE TRIGGER launched_run_is_fixed BEFORE UPDATE ON runs FOR EACH ROW WHEN (
    OLD.stopped_at IS NOT NULL
    OR (NEW.playbook_version_id, NEW.launched_by, NEW.source, NEW.message)
        IS DISTINCT FROM (OLD.playbook_version_id, OLD.launched_by, OLD.source, OLD.message)
) EXECUTE FUNCTION reject_change()
"""


def upgrade() -> None:
    _extend_runs()
    op.create_table(
        "run_people",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("run_id", sa.Uuid(), sa.ForeignKey("runs.id"), nullable=False),
        sa.Column(
            "contact_id", sa.Uuid(), sa.ForeignKey("contacts.id"), nullable=False, index=True
        ),
        sa.Column("created_at", UTC, server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("run_id", "contact_id"),
    )
    give_to_business("run_people", {"run_id": "runs", "contact_id": "contacts"})
    _extend_calls()
    op.execute(f"GRANT {ALSO_READ} ON calls TO {LOOKUP}")


def downgrade() -> None:
    op.execute(f"REVOKE {ALSO_READ} ON calls FROM {LOOKUP}")
    op.drop_constraint("fk_calls_run_id_contact_id", "calls")
    op.drop_index("uq_calls_one_open_per_person", "calls")
    # Dropping a column also drops the indexes and checks that use it.
    op.drop_column("calls", "attempt")
    op.drop_column("calls", "refusal")
    op.drop_column("calls", "provider_attempt_id")
    op.drop_table("run_people")
    op.execute("DROP TRIGGER launched_run_is_fixed ON runs")
    op.drop_column("runs", "stopped_by")
    op.drop_column("runs", "stopped_at")
    op.drop_column("runs", "message")
    op.drop_column("runs", "source")


def _extend_runs() -> None:
    source = sa.Enum(
        "phone",
        "browser",
        name="call_source",
        native_enum=False,
        create_constraint=True,
        length=32,
    )
    # Before this, a run could only be meant for the phone.
    op.add_column("runs", sa.Column("source", source, server_default="phone", nullable=False))
    op.alter_column("runs", "source", server_default=None)
    op.add_column("runs", sa.Column("message", sa.Text()))
    op.add_column("runs", sa.Column("stopped_at", UTC))
    op.add_column("runs", sa.Column("stopped_by", sa.Uuid(), sa.ForeignKey("users.id"), index=True))
    keep_within_business("runs", "stopped_by", "users")
    op.create_check_constraint("message_length", "runs", "char_length(message) BETWEEN 1 AND 300")
    op.create_check_constraint(
        "stopped_at_and_by_together", "runs", "(stopped_at IS NULL) = (stopped_by IS NULL)"
    )
    op.execute(LAUNCHED_RUN_IS_FIXED)


def _extend_calls() -> None:
    refusal = sa.Enum(
        *REFUSALS, name="not_called", native_enum=False, create_constraint=True, length=32
    )
    op.add_column("calls", sa.Column("attempt", sa.Integer()))
    op.add_column("calls", sa.Column("refusal", refusal))
    op.add_column("calls", sa.Column("provider_attempt_id", sa.Text()))
    op.create_foreign_key(
        None, "calls", "run_people", ["run_id", "contact_id"], ["run_id", "contact_id"]
    )
    op.create_index(
        "uq_calls_one_open_per_person",
        "calls",
        ["contact_id"],
        unique=True,
        postgresql_where=sa.text(
            "run_id IS NOT NULL AND state IN ('queued', 'dialing', 'dial_unknown', 'in_progress')"
        ),
    )
    op.create_index(
        "uq_calls_attempt",
        "calls",
        ["run_id", "contact_id", "attempt"],
        unique=True,
        postgresql_where=sa.text("state <> 'cancelled'"),
    )
    op.create_check_constraint("attempt_limit", "calls", "attempt BETWEEN 1 AND 2")
    op.create_check_constraint(
        "run_call_has_person_and_attempt",
        "calls",
        "num_nulls(run_id, attempt) IN (0, 2) AND (run_id IS NULL OR contact_id IS NOT NULL)",
    )
    op.create_check_constraint(
        "only_cancelled_is_refused", "calls", "refusal IS NULL OR state = 'cancelled'"
    )
