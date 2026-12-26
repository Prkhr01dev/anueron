"""What callers without a saved name call themselves

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op

from migrations.tenancy import add_business, keep_within_business, protect

revision = "0018"
down_revision = "0017"

# Calls from before this revision were never searched, so the worker now does it.
READ_OLD_CALLS = """
INSERT INTO jobs (id, business_id, kind, subject_id, status, attempts)
SELECT gen_random_uuid(), business_id, 'find_name', id, 'queued', 0 FROM calls
WHERE state = 'completed' AND erased_at IS NULL
"""


def upgrade() -> None:
    kind = sa.Enum(
        "person", "shop", name="named", native_enum=False, create_constraint=True, length=32
    )
    op.create_table(
        "said_names",
        sa.Column("call_id", sa.Uuid(), primary_key=True),
        sa.Column("kind", kind, primary_key=True),
        sa.Column("utterance_id", sa.Uuid(), nullable=False, index=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["utterance_id", "call_id"],
            ["utterances.id", "utterances.call_id"],
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("char_length(name) BETWEEN 1 AND 80", name="name_length"),
    )
    add_business("said_names")
    op.create_index(None, "said_names", ["business_id"])
    keep_within_business("said_names", "utterance_id", "utterances", "CASCADE")
    protect("said_names")
    _change_every_business(READ_OLD_CALLS)


def downgrade() -> None:
    _change_every_business("DELETE FROM jobs WHERE kind = 'find_name'")
    op.drop_table("said_names")


def _change_every_business(statement: str) -> None:
    """FORCE would hide every row from the login that owns the tables."""
    for table in ("calls", "jobs"):
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
    op.execute(statement)
    for table in ("calls", "jobs"):
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
