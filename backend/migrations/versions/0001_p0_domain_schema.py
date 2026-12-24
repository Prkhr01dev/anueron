"""P0 domain schema

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

revision = "0001"
down_revision = None

UTC = sa.DateTime(timezone=True)

TABLES = (
    "users",
    "sessions",
    "playbooks",
    "playbook_versions",
    "audit_events",
    "contacts",
    "consents",
    "suppressions",
    "runs",
    "calls",
    "utterances",
    "field_values",
    "value_evidence",
    "proposals",
    "approvals",
    "products",
    "orders",
    "order_lines",
    "stock_movements",
    "notifications",
)
CONFIRMED_BY_KEY = "fk_field_values_id_confirmed_by_utterance_id"
CALL_STATES = (
    "queued",
    "cancelled",
    "dialing",
    "dial_unknown",
    "in_progress",
    "processing",
    "completed",
    "ended_early",
    "not_reached",
)
NOTIFICATION_STATES = ("queued", "preview", "sent", "delivered", "failed", "unknown")
APPEND_ONLY = ("audit_events", "approvals", "orders", "order_lines", "stock_movements")

# 23001 is restrict_violation, which drivers raise as an integrity error like any constraint.
REJECT_CHANGE = """
CREATE FUNCTION reject_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% on % rejected by %', TG_OP, TG_TABLE_NAME, TG_NAME
        USING ERRCODE = 'restrict_violation';
END $$
"""
APPLY_STOCK_MOVEMENT = """
CREATE FUNCTION apply_stock_movement() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    UPDATE products SET available = available + NEW.change WHERE id = NEW.product_id;
    RETURN NULL;
END $$
"""
TRIGGERS = (
    """
    CREATE TRIGGER published_is_immutable BEFORE UPDATE OR DELETE ON playbook_versions
    FOR EACH ROW WHEN (OLD.published_at IS NOT NULL) EXECUTE FUNCTION reject_change()
    """,
    """
    CREATE TRIGGER apply_to_available AFTER INSERT ON stock_movements
    FOR EACH ROW EXECUTE FUNCTION apply_stock_movement()
    """,
    """
    CREATE TRIGGER available_starts_at_zero BEFORE INSERT ON products
    FOR EACH ROW WHEN (NEW.available <> 0) EXECUTE FUNCTION reject_change()
    """,
    # Depth 0 is a direct write; the ledger's own update runs inside its trigger, at depth 1.
    """
    CREATE TRIGGER available_follows_ledger BEFORE UPDATE ON products
    FOR EACH ROW WHEN (NEW.available <> OLD.available AND pg_trigger_depth() = 0)
    EXECUTE FUNCTION reject_change()
    """,
)


def upgrade() -> None:
    _create_identity_playbooks_audit()
    _create_contacts()
    _create_calls()
    _create_evidence()
    _create_actions()
    _create_commerce()
    _create_notifications()
    _create_triggers()


def downgrade() -> None:
    op.drop_constraint(CONFIRMED_BY_KEY, "field_values")
    for table in reversed(TABLES):
        op.drop_table(table)
    op.execute("DROP FUNCTION apply_stock_movement()")
    op.execute("DROP FUNCTION reject_change()")


def _entity_table(name: str, *items: sa.schema.SchemaItem) -> None:
    op.create_table(
        name,
        sa.Column("id", sa.Uuid(), primary_key=True),
        *items,
        sa.Column("created_at", UTC, server_default=sa.func.now(), nullable=False),
    )


def _enum(column: str, name: str, *values: str) -> sa.Column[str]:
    type_ = sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)
    return sa.Column(column, type_, nullable=False)


def _required_key(column: str, target: str) -> sa.Column[object]:
    return sa.Column(column, sa.Uuid(), sa.ForeignKey(target), nullable=False, index=True)


def _approval(*, nullable: bool = False) -> tuple[sa.schema.SchemaItem, ...]:
    """The generated constant makes the foreign key match approved decisions only."""
    return (
        sa.Column("approval_id", sa.Uuid(), nullable=nullable),
        sa.Column(
            "approval_decision",
            sa.String(32),
            sa.Computed("'approved'", persisted=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["approval_id", "approval_decision"], ["approvals.id", "approvals.decision"]
        ),
    )


def _create_identity_playbooks_audit() -> None:
    _entity_table(
        "users",
        sa.Column("email", sa.Text(), nullable=False, unique=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        _enum("role", "role", "owner", "manager", "demo"),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.CheckConstraint("email = lower(email)", name="email_lower_case"),
    )
    _entity_table(
        "sessions",
        sa.Column("token_hash", sa.LargeBinary(), nullable=False, unique=True),
        _required_key("user_id", "users.id"),
        sa.Column("expires_at", UTC, nullable=False),
    )
    _entity_table(
        "playbooks",
        sa.Column("key", sa.Text(), nullable=False, unique=True),
        sa.Column("name", sa.Text(), nullable=False),
    )
    _entity_table(
        "playbook_versions",
        sa.Column("playbook_id", sa.Uuid(), sa.ForeignKey("playbooks.id"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("spec", JSONB(), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("published_at", UTC),
        sa.Column("published_by", sa.Uuid(), sa.ForeignKey("users.id"), index=True),
        sa.UniqueConstraint("playbook_id", "version"),
        sa.CheckConstraint("version > 0", name="version_positive"),
        sa.CheckConstraint("revision > 0", name="revision_positive"),
        sa.CheckConstraint(
            "(published_at IS NULL) = (published_by IS NULL)", name="published_at_and_by_together"
        ),
    )
    op.create_index(
        "uq_playbook_versions_one_draft",
        "playbook_versions",
        ["playbook_id"],
        unique=True,
        postgresql_where=sa.text("published_at IS NULL"),
    )
    _entity_table(
        "audit_events",
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("users.id"), index=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("entity_type", sa.Text(), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.Column("detail", JSONB(), nullable=False),
    )


def _create_contacts() -> None:
    _entity_table(
        "contacts",
        _enum("kind", "contact_kind", "new", "shop", "dealer", "customer", "owner"),
        sa.Column("name", sa.Text()),
        sa.Column("language", sa.Text()),
        sa.Column("phone_encrypted", sa.LargeBinary(), nullable=False),
        sa.Column("phone_hash", sa.LargeBinary(), nullable=False, unique=True),
        sa.Column("phone_last4", sa.Text(), nullable=False),
        sa.CheckConstraint("octet_length(phone_hash) = 32", name="phone_hash_length"),
        sa.CheckConstraint("octet_length(phone_encrypted) > 28", name="phone_encrypted_length"),
        sa.CheckConstraint("phone_last4 ~ '^[0-9]{4}$'", name="phone_last4_digits"),
    )
    _entity_table(
        "consents",
        _required_key("contact_id", "contacts.id"),
        _enum("purpose", "consent_purpose", "ai_call", "public_demo", "whatsapp"),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("granted_at", UTC, nullable=False),
        sa.Column("withdrawn_at", UTC),
        sa.CheckConstraint("withdrawn_at >= granted_at", name="withdrawn_after_granted"),
    )
    op.create_index(
        "uq_consents_one_active",
        "consents",
        ["contact_id", "purpose"],
        unique=True,
        postgresql_where=sa.text("withdrawn_at IS NULL"),
    )
    _entity_table(
        "suppressions",
        sa.Column("phone_hash", sa.LargeBinary(), nullable=False, unique=True),
        sa.Column("method", sa.Text(), nullable=False),
        sa.CheckConstraint("octet_length(phone_hash) = 32", name="phone_hash_length"),
    )


def _create_calls() -> None:
    _entity_table(
        "runs",
        _required_key("playbook_version_id", "playbook_versions.id"),
        _required_key("launched_by", "users.id"),
        sa.UniqueConstraint("id", "playbook_version_id"),
    )
    _entity_table(
        "calls",
        _required_key("playbook_version_id", "playbook_versions.id"),
        sa.Column("run_id", sa.Uuid(), index=True),
        sa.Column("contact_id", sa.Uuid(), sa.ForeignKey("contacts.id"), index=True),
        _enum("direction", "direction", "inbound", "outbound"),
        _enum("source", "call_source", "phone", "browser"),
        _enum("state", "call_state", *CALL_STATES),
        sa.Column("interaction_id", sa.Text(), unique=True),
        sa.Column("nonce_hash", sa.LargeBinary()),
        sa.Column("cost_paise", sa.Integer()),
        sa.Column("started_at", UTC, index=True),
        sa.Column("ended_at", UTC),
        sa.Column("is_public_demo", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["run_id", "playbook_version_id"], ["runs.id", "runs.playbook_version_id"]
        ),
        sa.CheckConstraint("run_id IS NULL OR direction = 'outbound'", name="run_is_outbound"),
        sa.CheckConstraint(
            "direction = 'inbound' OR source = 'browser' "
            "OR (run_id IS NOT NULL AND contact_id IS NOT NULL)",
            name="outbound_phone_has_run_and_contact",
        ),
        sa.CheckConstraint("cost_paise >= 0", name="cost_not_negative"),
        sa.CheckConstraint("ended_at >= started_at", name="ended_after_started"),
        sa.CheckConstraint("octet_length(nonce_hash) = 32", name="nonce_hash_length"),
    )
    _entity_table(
        "utterances",
        sa.Column("call_id", sa.Uuid(), sa.ForeignKey("calls.id"), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        _enum("speaker", "speaker", "agent", "contact"),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("start_ms", sa.Integer(), nullable=False),
        sa.Column("end_ms", sa.Integer(), nullable=False),
        sa.UniqueConstraint("call_id", "seq"),
        sa.UniqueConstraint("id", "call_id"),
        sa.CheckConstraint("seq >= 0", name="seq_not_negative"),
        sa.CheckConstraint("start_ms >= 0 AND end_ms >= start_ms", name="valid_time_range"),
    )


def _create_evidence() -> None:
    _entity_table(
        "field_values",
        sa.Column("call_id", sa.Uuid(), sa.ForeignKey("calls.id"), nullable=False),
        sa.Column("field_key", sa.Text(), nullable=False),
        sa.Column("item_index", sa.Integer(), nullable=False),
        _enum("status", "value_status", "verified", "needs_review", "not_stated", "refused"),
        sa.Column("value", JSONB()),
        sa.Column("confirmed_by_utterance_id", sa.Uuid()),
        sa.Column("prism_score", sa.Float()),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.Text(), nullable=False),
        sa.UniqueConstraint("call_id", "field_key", "item_index"),
        sa.UniqueConstraint("id", "call_id"),
        sa.CheckConstraint(
            "status <> 'verified' OR (value IS NOT NULL AND confirmed_by_utterance_id IS NOT NULL)",
            name="verified_has_evidence",
        ),
        sa.CheckConstraint(
            "status NOT IN ('not_stated', 'refused') OR value IS NULL", name="blank_has_no_value"
        ),
        sa.CheckConstraint("item_index >= 0", name="item_index_not_negative"),
        sa.CheckConstraint("prism_score BETWEEN 0 AND 1", name="prism_score_is_probability"),
    )
    op.create_table(
        "value_evidence",
        sa.Column("field_value_id", sa.Uuid(), primary_key=True),
        sa.Column("utterance_id", sa.Uuid(), primary_key=True, index=True),
        sa.Column("call_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["field_value_id", "call_id"],
            ["field_values.id", "field_values.call_id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["utterance_id", "call_id"], ["utterances.id", "utterances.call_id"]
        ),
    )
    # The two tables reference each other, so this key can only be added once both exist.
    op.create_foreign_key(
        CONFIRMED_BY_KEY,
        "field_values",
        "value_evidence",
        ["id", "confirmed_by_utterance_id"],
        ["field_value_id", "utterance_id"],
    )


def _create_actions() -> None:
    _entity_table(
        "proposals",
        _required_key("call_id", "calls.id"),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("payload", JSONB(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        _enum("status", "proposal_status", "needs_review", "ready", "approved", "declined"),
        sa.Column("warnings", ARRAY(sa.Text()), nullable=False),
        sa.UniqueConstraint("id", "version", "status"),
        sa.Index(None, "status", "created_at"),
        sa.CheckConstraint("version > 0", name="version_positive"),
    )
    _entity_table(
        "approvals",
        sa.Column("proposal_id", sa.Uuid(), nullable=False, unique=True),
        sa.Column("proposal_version", sa.Integer(), nullable=False),
        _enum("decision", "decision", "approved", "declined"),
        _required_key("decided_by", "users.id"),
        sa.Column("original_payload", JSONB(), nullable=False),
        sa.Column("final_payload", JSONB()),
        sa.Column("reason", sa.Text()),
        sa.ForeignKeyConstraint(
            ["proposal_id", "proposal_version", "decision"],
            ["proposals.id", "proposals.version", "proposals.status"],
        ),
        sa.UniqueConstraint("id", "decision"),
        sa.CheckConstraint(
            "(decision = 'approved') = (final_payload IS NOT NULL)", name="approved_has_payload"
        ),
        sa.CheckConstraint(
            "decision = 'approved' OR coalesce(btrim(reason), '') <> ''",
            name="declined_has_reason",
        ),
    )


def _create_commerce() -> None:
    _entity_table(
        "products",
        sa.Column("name", sa.Text(), nullable=False, unique=True),
        sa.Column("aliases", ARRAY(sa.Text()), nullable=False),
        sa.Column("unit", sa.Text(), nullable=False),
        sa.Column("available", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_public_demo", sa.Boolean(), nullable=False),
        sa.CheckConstraint("available >= 0", name="available_not_negative"),
    )
    _entity_table("orders", *_approval(), sa.UniqueConstraint("approval_id"))
    _entity_table(
        "order_lines",
        sa.Column("order_id", sa.Uuid(), sa.ForeignKey("orders.id"), nullable=False),
        _required_key("product_id", "products.id"),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit", sa.Text(), nullable=False),
        sa.UniqueConstraint("order_id", "product_id"),
        sa.CheckConstraint("quantity > 0", name="quantity_positive"),
    )
    _entity_table(
        "stock_movements",
        _required_key("product_id", "products.id"),
        sa.Column("change", sa.Integer(), nullable=False),
        _enum("reason", "stock_reason", "opening_stock", "order", "adjustment"),
        *_approval(nullable=True),
        sa.Column("imported_by", sa.Uuid(), sa.ForeignKey("users.id"), index=True),
        sa.UniqueConstraint("approval_id", "product_id"),
        sa.CheckConstraint("change <> 0", name="change_not_zero"),
        sa.CheckConstraint("num_nonnulls(approval_id, imported_by) = 1", name="one_authority"),
        sa.CheckConstraint(
            "(reason = 'opening_stock') = (imported_by IS NOT NULL)", name="import_is_opening_stock"
        ),
        sa.CheckConstraint(
            "reason = 'adjustment' OR (change > 0) = (reason = 'opening_stock')",
            name="change_sign_fits_reason",
        ),
    )
    op.create_index(
        "uq_stock_movements_one_opening",
        "stock_movements",
        ["product_id"],
        unique=True,
        postgresql_where=sa.text("imported_by IS NOT NULL"),
    )


def _create_notifications() -> None:
    _entity_table(
        "notifications",
        *_approval(),
        _required_key("recipient_id", "contacts.id"),
        sa.Column("template", sa.Text(), nullable=False),
        _enum("status", "notification_status", *NOTIFICATION_STATES),
        sa.Column("provider_message_id", sa.Text(), unique=True),
        sa.UniqueConstraint("approval_id", "recipient_id", "template"),
    )


def _create_triggers() -> None:
    for statement in (REJECT_CHANGE, APPLY_STOCK_MOVEMENT, *TRIGGERS):
        op.execute(statement)
    for table in APPEND_ONLY:
        op.execute(
            f"CREATE TRIGGER append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON {table} "
            "FOR EACH STATEMENT EXECUTE FUNCTION reject_change()"
        )
