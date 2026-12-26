"""Indexes for the dashboard

The first two find a period's rows. The others find the few rows that still need a person.
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"


def upgrade() -> None:
    op.create_index(op.f("ix_orders_created_at"), "orders", ["created_at"])
    op.create_index(op.f("ix_usage_events_created_at"), "usage_events", ["created_at"])
    op.create_index(
        "ix_field_values_needs_review",
        "field_values",
        ["call_id"],
        postgresql_where=sa.text("status = 'needs_review'"),
    )
    op.create_index(
        "ix_notifications_problems",
        "notifications",
        ["approval_id"],
        postgresql_where=sa.text("status IN ('failed', 'unknown')"),
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_problems", "notifications")
    op.drop_index("ix_field_values_needs_review", "field_values")
    op.drop_index(op.f("ix_usage_events_created_at"), "usage_events")
    op.drop_index(op.f("ix_orders_created_at"), "orders")
