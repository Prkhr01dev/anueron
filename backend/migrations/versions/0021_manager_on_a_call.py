"""Whose phone rings when a caller asks for a person, and whether they answered

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op

revision = "0021"
down_revision = "0020"

CHECKS = {
    "manager_phone_whole": (
        "num_nulls(manager_phone_encrypted, manager_phone_hash, manager_phone_last4) IN (0, 3)"
    ),
    "manager_is_not_the_line": "manager_phone_hash <> phone_hash",
    "manager_phone_hash_length": "octet_length(manager_phone_hash) = 32",
    "manager_phone_last4_digits": "manager_phone_last4 ~ '^[0-9]{4}$'",
}


def upgrade() -> None:
    op.add_column("phone_lines", sa.Column("manager_phone_encrypted", sa.LargeBinary()))
    op.add_column("phone_lines", sa.Column("manager_phone_hash", sa.LargeBinary()))
    op.add_column("phone_lines", sa.Column("manager_phone_last4", sa.Text()))
    for name, rule in CHECKS.items():
        op.create_check_constraint(name, "phone_lines", rule)
    op.add_column("calls", sa.Column("manager_answered", sa.Boolean()))


def downgrade() -> None:
    op.drop_column("calls", "manager_answered")
    # The checks go with their columns.
    for column in ("manager_phone_last4", "manager_phone_hash", "manager_phone_encrypted"):
        op.drop_column("phone_lines", column)
