"""What one unit of a product costs, if the owner has said it

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op

revision = "0020"
down_revision = "0019"


def upgrade() -> None:
    """Products from before have no price: nobody has said one."""
    op.add_column("products", sa.Column("price_paise", sa.Integer(), nullable=True))
    op.create_check_constraint("price_positive", "products", "price_paise > 0")


def downgrade() -> None:
    op.drop_column("products", "price_paise")
