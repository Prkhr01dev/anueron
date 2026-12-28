"""Bills, and how an order left

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op

from migrations.tenancy import give_to_business

revision = "0023"
down_revision = "0022"


def upgrade() -> None:
    """Orders handed over before this have no details: nobody was asked."""
    way = sa.Enum(
        "vehicle",
        "collected",
        name="dispatch_way",
        native_enum=False,
        create_constraint=True,
        length=32,
    )
    op.create_table(
        "dispatches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("orders.id"), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("way", way, nullable=False),
        sa.Column("vehicle", sa.String()),
        sa.Column("vehicle_number", sa.String()),
        sa.Column("driver", sa.String()),
        sa.Column("supervisor", sa.String(), nullable=False),
        sa.Column("set_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False, index=True),
        _created_at(),
        sa.UniqueConstraint("order_id", "number"),
        sa.CheckConstraint("number > 0", name="number_positive"),
        sa.CheckConstraint(
            "num_nonnulls(vehicle, vehicle_number, driver) "
            "= CASE WHEN way = 'vehicle' THEN 3 ELSE 0 END",
            name="vehicle_has_details",
        ),
    )
    op.create_table(
        "bills",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("orders.id"), nullable=False, index=True),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("seller", sa.String(), nullable=False),
        sa.Column("seller_address", sa.String()),
        sa.Column("seller_phone", sa.String()),
        sa.Column("seller_gstin", sa.String()),
        sa.Column("note", sa.String()),
        sa.Column("delivery_paise", sa.Integer(), nullable=False),
        sa.Column("discount_paise", sa.Integer(), nullable=False),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False, index=True),
        _created_at(),
        sa.CheckConstraint("number > 0", name="number_positive"),
        sa.CheckConstraint("delivery_paise >= 0", name="delivery_not_negative"),
        sa.CheckConstraint("discount_paise >= 0", name="discount_not_negative"),
    )
    op.create_table(
        "bill_lines",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("bill_id", sa.Uuid(), sa.ForeignKey("bills.id"), nullable=False),
        sa.Column(
            "order_line_id",
            sa.Uuid(),
            sa.ForeignKey("order_lines.id"),
            nullable=False,
            index=True,
        ),
        sa.Column("price_paise", sa.Integer(), nullable=False),
        _created_at(),
        sa.UniqueConstraint("bill_id", "order_line_id"),
        sa.CheckConstraint("price_paise > 0", name="price_positive"),
    )
    give_to_business("dispatches", {"order_id": "orders", "set_by": "users"})
    give_to_business("bills", {"order_id": "orders", "created_by": "users"})
    give_to_business("bill_lines", {"bill_id": "bills", "order_line_id": "order_lines"})
    op.create_unique_constraint(None, "bills", ["business_id", "year", "number"])
    for table in ("dispatches", "bills", "bill_lines"):
        op.execute(
            f"CREATE TRIGGER append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON {table} "
            "FOR EACH STATEMENT EXECUTE FUNCTION reject_change()"
        )


def _created_at() -> sa.Column[object]:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def downgrade() -> None:
    for table in ("bill_lines", "bills", "dispatches"):
        op.drop_table(table)
