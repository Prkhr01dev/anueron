"""An index for decisions by day

Approvals counts the last week every 30 seconds on every screen, and the dashboard counts a period.
"""

from alembic import op

revision = "0013"
down_revision = "0012"


def upgrade() -> None:
    op.create_index(op.f("ix_approvals_created_at"), "approvals", ["created_at"])


def downgrade() -> None:
    op.drop_index(op.f("ix_approvals_created_at"), "approvals")
