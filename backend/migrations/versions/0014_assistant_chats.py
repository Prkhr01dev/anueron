"""Several chats with the assistant for each person, instead of one"""

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"


def upgrade() -> None:
    op.add_column("assistant_messages", sa.Column("chat_id", sa.Uuid()))
    # So far each person had one chat. FORCE would hide every row from the login that owns them.
    op.execute("ALTER TABLE assistant_messages NO FORCE ROW LEVEL SECURITY")
    op.execute("UPDATE assistant_messages SET chat_id = user_id")
    op.execute("ALTER TABLE assistant_messages FORCE ROW LEVEL SECURITY")
    op.alter_column("assistant_messages", "chat_id", nullable=False)
    op.drop_index("ix_assistant_messages_user_id_id", "assistant_messages")
    op.create_index(None, "assistant_messages", ["user_id", "chat_id", "id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_assistant_messages_user_id_chat_id_id"), "assistant_messages")
    op.create_index("ix_assistant_messages_user_id_id", "assistant_messages", ["user_id", "id"])
    op.drop_column("assistant_messages", "chat_id")
