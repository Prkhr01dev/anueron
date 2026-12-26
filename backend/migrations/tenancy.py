"""Gives a table to businesses. Every migration that creates a business table calls it.

Released migrations use these functions, so add new ones but never change what these do.
"""

from collections.abc import Mapping
from uuid import UUID

import sqlalchemy as sa
from alembic import op

APP, LOOKUP, OPERATOR = "anueron_app", "anueron_lookup", "anueron_operator"
CURRENT = "(current_setting('app.business_id'::text))::uuid"


def give_to_business(table: str, keys: Mapping[str, str] | None = None) -> None:
    """For a new, empty table with an `id`: `BusinessOwned` in `app/core/db.py`, as SQL.

    `keys` maps each column that holds the ID of another business table to that table.
    """
    add_business(table)
    op.create_unique_constraint(None, table, ["business_id", "id"])
    for column, target in (keys or {}).items():
        keep_within_business(table, column, target)
    protect(table)


def add_business(table: str, rows_belong_to: UUID | None = None) -> None:
    """Rows that exist get their business as a default, because some tables reject updates."""
    default = sa.text(f"'{rows_belong_to}'") if rows_belong_to else None
    column = sa.Column("business_id", sa.Uuid(), nullable=False, server_default=default)
    op.add_column(table, column)
    op.alter_column(table, "business_id", server_default=sa.text(CURRENT))
    op.create_foreign_key(None, table, "businesses", ["business_id"], ["id"])


def keep_within_business(table: str, column: str, target: str, ondelete: str | None = None) -> None:
    op.create_foreign_key(
        None,
        table,
        target,
        ["business_id", column],
        ["business_id", "id"],
        ondelete=ondelete,
    )


def protect(table: str) -> None:
    """Without this the app's role cannot even read the table, so forgetting it is noticed."""
    op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {table} TO {APP}")
    enforce_policies(table)
    op.execute(
        f"CREATE POLICY own_business ON {table} TO {APP} "
        f"USING (business_id = {CURRENT}) WITH CHECK (business_id = {CURRENT})"
    )


def enforce_policies(table: str) -> None:
    op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")


def allow_lookup(table: str, *columns: str) -> None:
    """Lets the lookup role read these columns of every business. Never add personal data."""
    op.execute(f"GRANT SELECT ({', '.join(columns)}) ON {table} TO {LOOKUP}")
    op.execute(f"CREATE POLICY lookup ON {table} FOR SELECT TO {LOOKUP} USING (true)")
