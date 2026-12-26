"""Links with which a person who forgot their password sets a new one"""

import sqlalchemy as sa
from alembic import op

from migrations.tenancy import allow_lookup, give_to_business

revision = "0016"
down_revision = "0015"

UTC = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "password_resets",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False, unique=True),
        sa.Column("token_hash", sa.LargeBinary(), nullable=False, unique=True),
        sa.Column("expires_at", UTC, nullable=False),
        sa.Column("created_at", UTC, server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("octet_length(token_hash) = 32", name="token_hash_length"),
    )
    give_to_business("password_resets", {"user_id": "users"})
    # Whoever opens the link is not signed in, so its business has to be found first.
    allow_lookup("password_resets", "business_id", "token_hash")


def downgrade() -> None:
    op.drop_table("password_resets")
