"""Deleting personal data, search by meaning, and themes in open answers

Constraint names come from the naming convention on `Base.metadata`.
"""

from uuid import UUID

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import ARRAY, REAL

from migrations.tenancy import add_business, give_to_business, keep_within_business, protect

revision = "0010"
down_revision = "0009"

UTC = sa.DateTime(timezone=True)

RUN_AND_CONTACT = (
    "direction = 'inbound' OR source = 'browser' OR (run_id IS NOT NULL AND contact_id IS NOT NULL)"
)
RUN_CALL = "num_nulls(run_id, attempt) IN (0, 2) AND (run_id IS NULL OR contact_id IS NOT NULL{})"
# Set for one transaction by `app/privacy/repository.py`, and by nothing else.
ERASING = "current_setting('app.erasing', true) IS NOT DISTINCT FROM 'on'"
NEW_PAYLOAD = "NEW.payload IS DISTINCT FROM OLD.payload AND NEW.version <= OLD.version"
NEW_ORIGINAL = "NEW.original_payload IS DISTINCT FROM OLD.original_payload"


def upgrade() -> None:
    op.add_column("calls", sa.Column("erased_at", UTC))
    op.drop_constraint(op.f("ck_calls_outbound_phone_has_run_and_contact"), "calls")
    op.create_check_constraint(
        "outbound_phone_has_run_and_contact",
        "calls",
        f"{RUN_AND_CONTACT} OR (run_id IS NOT NULL AND erased_at IS NOT NULL)",
    )
    op.drop_constraint(op.f("ck_calls_run_call_has_person_and_attempt"), "calls")
    op.create_check_constraint(
        "run_call_has_person_and_attempt", "calls", RUN_CALL.format(" OR erased_at IS NOT NULL")
    )
    op.create_check_constraint(
        "erased_is_private_and_silent",
        "calls",
        "erased_at IS NULL OR (recording_ms IS NULL AND NOT is_public_demo)",
    )
    _allow_erasing()
    _create_exchanges()
    _create_themes()


def downgrade() -> None:
    for table in ("grouped_answers", "themes", "answer_groupings", "exchanges"):
        op.drop_table(table)
    _forbid_erasing()
    op.drop_constraint(op.f("ck_calls_erased_is_private_and_silent"), "calls")
    op.drop_constraint(op.f("ck_calls_outbound_phone_has_run_and_contact"), "calls")
    op.create_check_constraint("outbound_phone_has_run_and_contact", "calls", RUN_AND_CONTACT)
    op.drop_constraint(op.f("ck_calls_run_call_has_person_and_attempt"), "calls")
    op.create_check_constraint("run_call_has_person_and_attempt", "calls", RUN_CALL.format(""))
    op.drop_column("calls", "erased_at")


def _create_exchanges() -> None:
    op.create_table(
        "exchanges",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("call_id", sa.Uuid(), sa.ForeignKey("calls.id"), nullable=False),
        sa.Column("first_seq", sa.Integer(), nullable=False),
        sa.Column("last_seq", sa.Integer(), nullable=False),
        sa.Column("embedding", ARRAY(REAL()), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("created_at", UTC, server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("call_id", "first_seq"),
        sa.CheckConstraint("first_seq >= 0 AND last_seq >= first_seq", name="valid_lines"),
        sa.CheckConstraint("cardinality(embedding) = 768", name="embedding_size"),
    )
    give_to_business("exchanges", {"call_id": "calls"})


def _create_themes() -> None:
    op.create_table(
        "answer_groupings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "playbook_id", sa.Uuid(), sa.ForeignKey("playbooks.id"), nullable=False, index=True
        ),
        sa.Column("field_key", sa.Text(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("model", sa.Text(), nullable=False),
        sa.Column("prompt_version", sa.Text(), nullable=False),
        sa.Column("grouped_at", UTC),
        sa.Column("created_at", UTC, server_default=sa.func.now(), nullable=False),
        sa.Index(None, "day", "playbook_id", "field_key"),
    )
    give_to_business("answer_groupings", {"playbook_id": "playbooks"})
    op.create_table(
        "themes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _grouping_id(index=True),
        sa.Column("label", sa.Text(), nullable=False),
        sa.Column("created_at", UTC, server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("id", "grouping_id"),
        sa.CheckConstraint(r"label !~ '\d' AND char_length(label) <= 80", name="label_is_plain"),
    )
    give_to_business("themes")
    keep_within_business("themes", "grouping_id", "answer_groupings", "CASCADE")
    op.create_table(
        "grouped_answers",
        _grouping_id(primary_key=True),
        sa.Column(
            "field_value_id",
            sa.Uuid(),
            sa.ForeignKey("field_values.id"),
            primary_key=True,
            index=True,
        ),
        sa.Column("theme_id", sa.Uuid()),
        sa.ForeignKeyConstraint(["theme_id", "grouping_id"], ["themes.id", "themes.grouping_id"]),
    )
    add_business("grouped_answers")
    op.create_index(None, "grouped_answers", ["business_id"])
    keep_within_business("grouped_answers", "grouping_id", "answer_groupings", "CASCADE")
    keep_within_business("grouped_answers", "field_value_id", "field_values")
    keep_within_business("grouped_answers", "theme_id", "themes")
    protect("grouped_answers")


def _grouping_id(**options: bool) -> sa.Column[UUID]:
    key = sa.ForeignKey("answer_groupings.id", ondelete="CASCADE")
    return sa.Column("grouping_id", sa.Uuid(), key, nullable=False, **options)


def _allow_erasing() -> None:
    """Decisions lose their free text under a privacy deletion, and nothing else (SECURITY O5)."""
    for table in ("approvals", "proposal_edits"):
        op.execute(f"DROP TRIGGER append_only ON {table}")
    _reject("append_only", "UPDATE", "approvals", f"NOT ({ERASING})", each="STATEMENT")
    _reject("append_only_always", "DELETE OR TRUNCATE", "approvals", each="STATEMENT")
    _reject("append_only", "UPDATE OR DELETE", "proposal_edits", f"NOT ({ERASING})", "STATEMENT")
    _reject("append_only_always", "TRUNCATE", "proposal_edits", each="STATEMENT")
    _reject(
        "decision_stays",
        "UPDATE",
        "approvals",
        "(NEW.id, NEW.proposal_id, NEW.proposal_version, NEW.decision, NEW.decided_by, "
        "NEW.created_at) IS DISTINCT FROM (OLD.id, OLD.proposal_id, OLD.proposal_version, "
        "OLD.decision, OLD.decided_by, OLD.created_at)",
    )
    _replace_proposal_triggers(f"NOT ({ERASING}) AND ")


def _forbid_erasing() -> None:
    _replace_proposal_triggers("")
    op.execute("DROP TRIGGER decision_stays ON approvals")
    op.execute("DROP TRIGGER append_only_always ON approvals")
    op.execute("DROP TRIGGER append_only_always ON proposal_edits")
    for table in ("approvals", "proposal_edits"):
        op.execute(f"DROP TRIGGER append_only ON {table}")
        _reject("append_only", "UPDATE OR DELETE OR TRUNCATE", table, each="STATEMENT")


def _replace_proposal_triggers(unless: str) -> None:
    for name, rule in (
        ("original_payload_is_immutable", NEW_ORIGINAL),
        ("new_payload_needs_new_version", NEW_PAYLOAD),
    ):
        op.execute(f"DROP TRIGGER {name} ON proposals")
        _reject(name, "UPDATE", "proposals", f"{unless}{rule}")


def _reject(name: str, events: str, table: str, when: str = "", each: str = "ROW") -> None:
    condition = f"WHEN ({when}) " if when else ""
    op.execute(
        f"CREATE TRIGGER {name} BEFORE {events} ON {table} "
        f"FOR EACH {each} {condition}EXECUTE FUNCTION reject_change()"
    )
