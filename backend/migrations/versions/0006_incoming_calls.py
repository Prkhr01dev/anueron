"""Incoming calls and webhooks

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"

UTC = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "phone_lines",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("phone_hash", sa.LargeBinary(), nullable=False, unique=True),
        sa.Column("phone_last4", sa.Text(), nullable=False),
        sa.Column(
            "playbook_id", sa.Uuid(), sa.ForeignKey("playbooks.id"), nullable=False, index=True
        ),
        sa.Column("created_at", UTC, server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("octet_length(phone_hash) = 32", name="phone_hash_length"),
        sa.CheckConstraint("phone_last4 ~ '^[0-9]{4}$'", name="phone_last4_digits"),
    )
    op.create_table(
        "webhook_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("event_key", sa.Text(), nullable=False, unique=True),
        sa.Column("call_id", sa.Uuid(), sa.ForeignKey("calls.id"), nullable=False, index=True),
        sa.Column("created_at", UTC, server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("webhook_events")
    op.drop_table("phone_lines")
