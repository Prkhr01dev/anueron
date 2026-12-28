"""Who has only the free call

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op

from app.core.tenancy import OPERATOR_ROLE

revision = "0022"
down_revision = "0021"


def upgrade() -> None:
    op.add_column(
        "businesses", sa.Column("plan", sa.String(32), server_default="free", nullable=False)
    )
    # The operator vouched for these before there were plans, so they keep working as they did.
    op.execute("UPDATE businesses SET plan = 'full' WHERE may_reach_people")
    op.create_check_constraint("plan", "businesses", "plan IN ('free', 'full')")
    op.execute(f"GRANT UPDATE (plan) ON businesses TO {OPERATOR_ROLE}")


def downgrade() -> None:
    # The check and the right go with the column.
    op.drop_column("businesses", "plan")
