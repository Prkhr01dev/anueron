"""Opt-outs that are said in a call, and what the gate asks about them

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op

from migrations.tenancy import LOOKUP, add_business, allow_lookup, keep_within_business, protect

revision = "0012"
down_revision = "0011"

# Before a phone rings, the gate looks for unread calls with that number in every business.
ALSO_READ = "SELECT (contact_id, opt_out, erased_at)"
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
# Phone calls from before this revision were never searched, so the worker now does it.
READ_OLD_CALLS = """
INSERT INTO jobs (id, business_id, kind, subject_id, status, attempts)
SELECT gen_random_uuid(), business_id, 'find_opt_out', id, 'queued', 0 FROM calls
WHERE state = 'completed' AND source = 'phone' AND erased_at IS NULL
"""


def upgrade() -> None:
    opt_out = sa.Enum(
        "none",
        "unsure",
        "asked",
        name="opt_out",
        native_enum=False,
        create_constraint=True,
        length=32,
    )
    op.add_column("calls", sa.Column("opt_out", opt_out))
    _allow_refusals(*REFUSALS, "earlier_call_unread")
    _create_lines()
    op.create_index(None, "contacts", ["phone_hash"])
    op.execute(f"GRANT {ALSO_READ} ON calls TO {LOOKUP}")
    allow_lookup("contacts", "business_id", "id", "phone_hash")
    _change_every_business(READ_OLD_CALLS)


def downgrade() -> None:
    _change_every_business("DELETE FROM jobs WHERE kind = 'find_opt_out'")
    op.execute("DROP POLICY lookup ON contacts")
    op.execute(f"REVOKE ALL ON contacts FROM {LOOKUP}")
    op.execute(f"REVOKE {ALSO_READ} ON calls FROM {LOOKUP}")
    op.drop_index(op.f("ix_contacts_phone_hash"), "contacts")
    op.drop_table("opt_out_lines")
    _change_every_business(
        "UPDATE calls SET refusal = 'suppressed' WHERE refusal = 'earlier_call_unread'"
    )
    _allow_refusals(*REFUSALS)
    # Dropping a column also drops its checks.
    op.drop_column("calls", "opt_out")


def _create_lines() -> None:
    op.create_table(
        "opt_out_lines",
        sa.Column("utterance_id", sa.Uuid(), primary_key=True),
        sa.Column("call_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["utterance_id", "call_id"],
            ["utterances.id", "utterances.call_id"],
            ondelete="CASCADE",
        ),
    )
    add_business("opt_out_lines")
    op.create_index(None, "opt_out_lines", ["business_id"])
    keep_within_business("opt_out_lines", "utterance_id", "utterances", "CASCADE")
    protect("opt_out_lines")


def _allow_refusals(*refusals: str) -> None:
    op.drop_constraint(op.f("ck_calls_not_called"), "calls")
    op.create_check_constraint("not_called", "calls", sa.column("refusal").in_(refusals))


def _change_every_business(statement: str) -> None:
    """FORCE would hide every row from the login that owns the tables."""
    for table in ("calls", "jobs"):
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
    op.execute(statement)
    for table in ("calls", "jobs"):
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
