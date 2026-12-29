"""What one business may spend, if the operator has set it

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op

from app.core.tenancy import OPERATOR_ROLE

revision = "0024"
down_revision = "0023"


def upgrade() -> None:
    op.add_column("businesses", sa.Column("spend_cap_paise", sa.Integer()))
    op.create_check_constraint("spend_cap_not_negative", "businesses", "spend_cap_paise >= 0")
    op.execute(f"GRANT UPDATE (spend_cap_paise) ON businesses TO {OPERATOR_ROLE}")


def downgrade() -> None:
    # The check and the right go with the column.
    op.drop_column("businesses", "spend_cap_paise")
