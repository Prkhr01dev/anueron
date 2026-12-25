"""WhatsApp delivery

Constraint names come from the naming convention on `Base.metadata`.
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY

revision = "0005"
down_revision = "0004"

OLD_STATES = ("queued", "preview", "sent", "delivered", "failed", "unknown")
NEW_STATES = ("queued", "preview", "sending", "sent", "delivered", "failed", "unknown")
CHECKS = {
    "problem_has_reason": "(status IN ('failed', 'unknown')) = (reason IS NOT NULL)",
    "reason_is_code": "reason ~ '^[a-z0-9_]{1,64}$'",
    "sent_has_provider_id": (
        "status NOT IN ('sent', 'delivered') OR provider_message_id IS NOT NULL"
    ),
    "unsent_has_no_provider_id": (
        "status NOT IN ('queued', 'preview', 'sending', 'unknown') OR provider_message_id IS NULL"
    ),
}
TRIGGERS = {
    # Previews, unclear results and delivered messages are final. Nothing sent is queued again.
    "message_leaves_once": """
    CREATE TRIGGER message_leaves_once BEFORE UPDATE ON notifications
    FOR EACH ROW WHEN (NEW.status <> OLD.status AND (
        OLD.status IN ('preview', 'unknown', 'delivered')
        OR (NEW.status IN ('queued', 'sending') AND OLD.status NOT IN ('queued', 'sending'))
    ))
    EXECUTE FUNCTION reject_change()
    """,
    "message_is_as_approved": """
    CREATE TRIGGER message_is_as_approved BEFORE UPDATE ON notifications
    FOR EACH ROW WHEN (
        (NEW.approval_id, NEW.recipient_id, NEW.template, NEW.language, NEW.parameters, NEW.body)
        IS DISTINCT FROM
        (OLD.approval_id, OLD.recipient_id, OLD.template, OLD.language, OLD.parameters, OLD.body)
    )
    EXECUTE FUNCTION reject_change()
    """,
}


def upgrade() -> None:
    # No release has written a notification yet, so there are no rows to fill in.
    op.add_column("notifications", sa.Column("language", sa.Text(), nullable=False))
    op.add_column("notifications", sa.Column("parameters", ARRAY(sa.Text()), nullable=False))
    op.add_column("notifications", sa.Column("body", sa.Text(), nullable=False))
    op.add_column("notifications", sa.Column("reason", sa.Text()))
    _allow_states(NEW_STATES)
    for name, rule in CHECKS.items():
        op.create_check_constraint(name, "notifications", rule)
    for statement in TRIGGERS.values():
        op.execute(statement)


def downgrade() -> None:
    for name in TRIGGERS:
        op.execute(f"DROP TRIGGER {name} ON notifications")
    for name in CHECKS:
        op.drop_constraint(op.f(f"ck_notifications_{name}"), "notifications")
    op.execute("UPDATE notifications SET status = 'unknown' WHERE status = 'sending'")
    _allow_states(OLD_STATES)
    for column in ("reason", "body", "parameters", "language"):
        op.drop_column("notifications", column)


def _allow_states(states: tuple[str, ...]) -> None:
    op.drop_constraint(op.f("ck_notifications_notification_status"), "notifications")
    allowed = ", ".join(f"'{state}'" for state in states)
    op.create_check_constraint("notification_status", "notifications", f"status IN ({allowed})")
