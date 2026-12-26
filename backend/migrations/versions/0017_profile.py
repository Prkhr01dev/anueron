"""A person's own name, and a business that its owner can rename"""

import sqlalchemy as sa
from alembic import op

from app.core.tenancy import APP_ROLE

revision = "0017"
down_revision = "0016"

_NOT_BLANK = "name_not_blank"


def upgrade() -> None:
    op.add_column("users", sa.Column("name", sa.Text()))
    op.create_check_constraint(_NOT_BLANK, "users", "btrim(name) <> ''")
    # The policy keeps it to its own row. `may_reach_people` stays the operator's.
    op.execute(f"GRANT UPDATE (name) ON businesses TO {APP_ROLE}")


def downgrade() -> None:
    op.execute(f"REVOKE UPDATE (name) ON businesses FROM {APP_ROLE}")
    op.drop_constraint(op.f(f"ck_users_{_NOT_BLANK}"), "users")
    op.drop_column("users", "name")
