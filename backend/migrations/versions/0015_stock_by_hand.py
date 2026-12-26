"""Stock that arrives, entered by a person"""

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"

_AUTHORITY = "one_authority"
_REASON = "entered_is_arrival"


def upgrade() -> None:
    op.add_column("stock_movements", sa.Column("entered_by", sa.Uuid()))
    op.create_foreign_key(None, "stock_movements", "users", ["entered_by"], ["id"])
    # And with the business, so nobody can be named in the ledger of another one.
    op.create_foreign_key(
        None, "stock_movements", "users", ["business_id", "entered_by"], ["business_id", "id"]
    )
    op.create_index(None, "stock_movements", ["entered_by"])
    op.drop_constraint(op.f(f"ck_stock_movements_{_AUTHORITY}"), "stock_movements")
    op.create_check_constraint(
        _AUTHORITY,
        "stock_movements",
        "num_nonnulls(approval_id, imported_by, entered_by) = 1",
    )
    op.create_check_constraint(
        _REASON,
        "stock_movements",
        "entered_by IS NULL OR (reason = 'adjustment' AND change > 0)",
    )


def downgrade() -> None:
    """Fails while such stock exists: the ledger cannot lose rows."""
    op.drop_constraint(op.f(f"ck_stock_movements_{_REASON}"), "stock_movements")
    op.drop_constraint(op.f(f"ck_stock_movements_{_AUTHORITY}"), "stock_movements")
    op.create_check_constraint(
        _AUTHORITY, "stock_movements", "num_nonnulls(approval_id, imported_by) = 1"
    )
    op.drop_index(op.f("ix_stock_movements_entered_by"), "stock_movements")
    op.drop_column("stock_movements", "entered_by")
