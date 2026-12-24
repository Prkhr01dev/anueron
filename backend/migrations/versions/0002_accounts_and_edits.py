"""Invitations, the spec each call used, and proposal edit history

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002"
down_revision = "0001"

UTC = sa.DateTime(timezone=True)

TRIGGERS = (
    """
    CREATE TRIGGER playbook_spec_is_immutable BEFORE UPDATE ON calls
    FOR EACH ROW WHEN (NEW.playbook_spec IS DISTINCT FROM OLD.playbook_spec)
    EXECUTE FUNCTION reject_change()
    """,
    """
    CREATE TRIGGER original_payload_is_immutable BEFORE UPDATE ON proposals
    FOR EACH ROW WHEN (NEW.original_payload IS DISTINCT FROM OLD.original_payload)
    EXECUTE FUNCTION reject_change()
    """,
    # An approval names the version a person saw, so a version must never change its content.
    """
    CREATE TRIGGER new_payload_needs_new_version BEFORE UPDATE ON proposals
    FOR EACH ROW WHEN (NEW.payload IS DISTINCT FROM OLD.payload AND NEW.version <= OLD.version)
    EXECUTE FUNCTION reject_change()
    """,
    """
    CREATE TRIGGER append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON proposal_edits
    FOR EACH STATEMENT EXECUTE FUNCTION reject_change()
    """,
)


def upgrade() -> None:
    _create_invitations()
    # No release has written a call or a proposal yet, so there are no rows to fill in.
    op.add_column("calls", sa.Column("playbook_spec", JSONB(), nullable=False))
    op.add_column("proposals", sa.Column("original_payload", JSONB(), nullable=False))
    op.create_check_constraint(
        "starts_as_original", "proposals", "version > 1 OR payload = original_payload"
    )
    _create_proposal_edits()
    for statement in TRIGGERS:
        op.execute(statement)


def downgrade() -> None:
    op.drop_table("proposal_edits")
    op.execute("DROP TRIGGER new_payload_needs_new_version ON proposals")
    op.execute("DROP TRIGGER original_payload_is_immutable ON proposals")
    op.execute("DROP TRIGGER playbook_spec_is_immutable ON calls")
    op.drop_column("proposals", "original_payload")
    op.drop_column("calls", "playbook_spec")
    op.drop_table("invitations")


def _create_invitations() -> None:
    role = sa.Enum(
        "owner",
        "manager",
        "demo",
        name="role",
        native_enum=False,
        create_constraint=True,
        length=32,
    )
    op.create_table(
        "invitations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.Text(), nullable=False),
        sa.Column("role", role, nullable=False),
        sa.Column("token_hash", sa.LargeBinary(), nullable=False, unique=True),
        sa.Column("invited_by", sa.Uuid(), sa.ForeignKey("users.id"), index=True),
        sa.Column("expires_at", UTC, nullable=False),
        sa.Column("accepted_at", UTC),
        sa.Column("revoked_at", UTC),
        sa.Column("created_at", UTC, server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("email = lower(email)", name="email_lower_case"),
        sa.CheckConstraint("role <> 'demo'", name="role_is_staff"),
        sa.CheckConstraint("octet_length(token_hash) = 32", name="token_hash_length"),
        sa.CheckConstraint("num_nonnulls(accepted_at, revoked_at) <= 1", name="one_outcome"),
    )
    op.create_index(
        "uq_invitations_one_open",
        "invitations",
        ["email"],
        unique=True,
        postgresql_where=sa.text("accepted_at IS NULL AND revoked_at IS NULL"),
    )


def _create_proposal_edits() -> None:
    op.create_table(
        "proposal_edits",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("proposal_id", sa.Uuid(), sa.ForeignKey("proposals.id"), nullable=False),
        sa.Column("from_version", sa.Integer(), nullable=False),
        sa.Column("before", JSONB(), nullable=False),
        sa.Column("after", JSONB(), nullable=False),
        sa.Column("edited_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("created_at", UTC, server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("proposal_id", "from_version"),
        sa.CheckConstraint("from_version > 0", name="from_version_positive"),
    )
