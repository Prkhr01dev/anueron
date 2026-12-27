"""How far an approved order is, as a person says it

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op

from migrations.tenancy import give_to_business

revision = "0019"
down_revision = "0018"


def upgrade() -> None:
    """Orders from before have no step, so they are still to prepare: nobody said otherwise."""
    stage = sa.Enum(
        "to_prepare",
        "ready",
        "handed_over",
        name="order_stage",
        native_enum=False,
        create_constraint=True,
        length=32,
    )
    op.create_table(
        "order_steps",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("stage", stage, nullable=False),
        sa.Column("set_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint("order_id", "number"),
        sa.CheckConstraint("number > 0", name="number_positive"),
        sa.CheckConstraint("number > 1 OR stage <> 'to_prepare'", name="first_moves_on"),
    )
    give_to_business("order_steps", {"order_id": "orders", "set_by": "users"})
    op.execute(
        "CREATE TRIGGER append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON order_steps "
        "FOR EACH STATEMENT EXECUTE FUNCTION reject_change()"
    )


def downgrade() -> None:
    op.drop_table("order_steps")
