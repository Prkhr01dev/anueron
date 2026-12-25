"""Evidence pipeline: quotes, review reasons, paid requests and one proposal per action

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"

REVIEW_REASONS = (
    "not_checked",
    "unclear",
    "no_evidence",
    "quote_not_found",
    "contact_not_heard",
    "not_heard",
    "not_allowed",
    "changed_later",
    "no_match",
    "several_matches",
    "unit_unclear",
    "not_sure",
)


def upgrade() -> None:
    # No release has written a value or a proposal yet, so there are no rows to fill in.
    op.add_column("value_evidence", sa.Column("quote", sa.Text(), nullable=False))
    reason = sa.Enum(
        *REVIEW_REASONS,
        name="review_reason",
        native_enum=False,
        create_constraint=True,
        length=32,
    )
    op.add_column("field_values", sa.Column("review_reason", reason))
    op.create_check_constraint(
        "only_review_has_reason",
        "field_values",
        "review_reason IS NULL OR status = 'needs_review'",
    )
    op.create_check_constraint(
        "verified_was_checked", "field_values", "status <> 'verified' OR prism_score IS NOT NULL"
    )
    op.drop_index("ix_proposals_call_id", "proposals")
    op.create_unique_constraint(None, "proposals", ["call_id", "action"])
    op.add_column("jobs", sa.Column("last_run_at", sa.DateTime(timezone=True)))
    _create_usage_events()


def downgrade() -> None:
    op.drop_table("usage_events")
    op.drop_column("jobs", "last_run_at")
    op.drop_constraint("uq_proposals_call_id_action", "proposals")
    op.create_index("ix_proposals_call_id", "proposals", ["call_id"])
    op.drop_constraint("ck_field_values_verified_was_checked", "field_values")
    # Dropping a column also drops its checks.
    op.drop_column("field_values", "review_reason")
    op.drop_column("value_evidence", "quote")


def _create_usage_events() -> None:
    op.create_table(
        "usage_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("call_id", sa.Uuid(), sa.ForeignKey("calls.id"), index=True),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.Text(), nullable=False),
        sa.Column("cost_paise", sa.Integer(), nullable=False),
        sa.Column("input_tokens", sa.Integer()),
        sa.Column("output_tokens", sa.Integer()),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint("cost_paise >= 0", name="cost_not_negative"),
        sa.CheckConstraint("input_tokens >= 0 AND output_tokens >= 0", name="tokens_not_negative"),
        sa.CheckConstraint("latency_ms >= 0", name="latency_not_negative"),
    )
