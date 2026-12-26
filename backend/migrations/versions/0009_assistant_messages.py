"""The assistant's messages

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from migrations.tenancy import give_to_business

revision = "0009"
down_revision = "0008"


def upgrade() -> None:
    op.create_table(
        "assistant_messages",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("file", postgresql.JSONB(), nullable=True),
        sa.Column("reply", sa.Text(), nullable=False),
        sa.Column("outline", sa.Text(), nullable=False),
        sa.Column("cards", postgresql.JSONB(), nullable=False),
        sa.Column("suggestions", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column("phones_encrypted", postgresql.ARRAY(sa.LargeBinary()), nullable=False),
        sa.Column("phones_hash", postgresql.ARRAY(sa.LargeBinary()), nullable=False),
        sa.Column("prompt_version", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "cardinality(phones_encrypted) = cardinality(phones_hash)", name="phones_are_sealed"
        ),
    )
    give_to_business("assistant_messages", {"user_id": "users"})
    op.create_index("ix_assistant_messages_user_id_id", "assistant_messages", ["user_id", "id"])


def downgrade() -> None:
    op.drop_table("assistant_messages")
