"""Several businesses on one deployment, kept apart by row-level security

Constraint names come from the naming convention on `Base.metadata`.
"""

from uuid import UUID

import sqlalchemy as sa
from alembic import op

from app.core.ids import new_id
from migrations.tenancy import (
    APP,
    CURRENT,
    LOOKUP,
    OPERATOR,
    add_business,
    allow_lookup,
    enforce_policies,
    keep_within_business,
    protect,
)

revision = "0007"
down_revision = "0006"

UTC = sa.DateTime(timezone=True)

# Every table, and which of its columns hold the ID of another one.
TABLES: dict[str, dict[str, str]] = {
    "users": {},
    "sessions": {"user_id": "users"},
    "invitations": {"invited_by": "users"},
    "playbooks": {},
    "playbook_versions": {"playbook_id": "playbooks", "published_by": "users"},
    "audit_events": {"actor_id": "users"},
    "contacts": {},
    "consents": {"contact_id": "contacts"},
    "suppressions": {},
    "runs": {"playbook_version_id": "playbook_versions", "launched_by": "users"},
    "calls": {
        "playbook_version_id": "playbook_versions",
        "run_id": "runs",
        "contact_id": "contacts",
        "tester_id": "users",
    },
    "phone_lines": {"playbook_id": "playbooks"},
    "utterances": {"call_id": "calls"},
    "field_values": {"call_id": "calls"},
    "value_evidence": {"field_value_id": "field_values", "utterance_id": "utterances"},
    "usage_events": {"call_id": "calls"},
    "webhook_events": {"call_id": "calls"},
    "proposals": {"call_id": "calls"},
    "proposal_edits": {"proposal_id": "proposals", "edited_by": "users"},
    "approvals": {"proposal_id": "proposals", "decided_by": "users"},
    "products": {},
    "orders": {"approval_id": "approvals"},
    "order_lines": {"order_id": "orders", "product_id": "products"},
    "stock_movements": {
        "product_id": "products",
        "approval_id": "approvals",
        "imported_by": "users",
    },
    "notifications": {"approval_id": "approvals", "recipient_id": "contacts"},
    "jobs": {},
}
WITHOUT_ID = "value_evidence"
# Two businesses may use the same key or name, or know the same person.
UNIQUE_IN_BUSINESS = {
    "playbooks": "key",
    "products": "name",
    "contacts": "phone_hash",
    "suppressions": "phone_hash",
}
# What may be read before a business is known. No name, number, email or anything a person said,
# except that signing in has to find an email.
LOOKUPS = {
    "sessions": ("business_id", "token_hash"),
    "users": ("business_id", "email"),
    "invitations": ("business_id", "token_hash"),
    "calls": (
        "business_id",
        "nonce_hash",
        "interaction_id",
        "source",
        "state",
        "created_at",
        "started_at",
        "cost_paise",
    ),
    "usage_events": ("business_id", "created_at", "cost_paise"),
    "phone_lines": ("business_id", "phone_hash"),
    "notifications": ("business_id", "id", "provider_message_id", "status"),
    "jobs": ("business_id", "id", "subject_id", "kind", "status", "run_after", "leased_until"),
}

# Roles belong to the whole server, and test databases are migrated in parallel. Whoever comes
# second finds the role there. Roles stay after a downgrade, because other databases may use them.
CREATE_ROLE = """
DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{role}') THEN
        CREATE ROLE {role} NOLOGIN;
    END IF;
EXCEPTION WHEN duplicate_object OR unique_violation THEN NULL;
END $$
"""
# Without superuser rights, the app's own login may only switch to a role it is a member of. It must
# not inherit from one: the login itself would then see all that the lookup role may see.
JOIN_ROLE = """
DO $$ BEGIN
    IF NOT pg_has_role(current_user, '{role}', 'SET') THEN
        GRANT {role} TO CURRENT_USER WITH INHERIT FALSE, SET TRUE;
    END IF;
    IF pg_has_role(current_user, '{role}', 'USAGE')
        AND NOT (SELECT rolsuper FROM pg_roles WHERE rolname = current_user)
    THEN
        RAISE EXCEPTION 'An administrator must run: GRANT {role} TO % WITH INHERIT FALSE, SET TRUE',
            current_user;
    END IF;
EXCEPTION WHEN unique_violation THEN NULL;
END $$
"""

# The last line of defence, below every check in the code.
REQUIRE_PERMISSION = """
CREATE FUNCTION require_permission_to_reach_people() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (
        SELECT FROM businesses WHERE id = NEW.business_id AND may_reach_people
    ) THEN
        RAISE EXCEPTION '% on % rejected by %', TG_OP, TG_TABLE_NAME, TG_NAME
            USING ERRCODE = 'restrict_violation';
    END IF;
    RETURN NEW;
END $$
"""
REACHES_PEOPLE = {
    "calls": ("INSERT OR UPDATE OF state", "WHEN (NEW.state = 'dialing')"),
    "notifications": ("INSERT OR UPDATE OF status", "WHEN (NEW.status = 'sending')"),
    "phone_lines": ("INSERT OR UPDATE", ""),
}


def upgrade() -> None:
    _create_roles()
    _create_businesses()
    first = _business_for_existing_rows()
    for table in TABLES:
        add_business(table, first)
        if table == WITHOUT_ID:
            op.create_index(None, table, ["business_id"])
        else:
            op.create_unique_constraint(None, table, ["business_id", "id"])
    for table, keys in TABLES.items():
        for column, target in keys.items():
            # Its evidence goes with a value that is replaced, as before.
            ondelete = "CASCADE" if target == "field_values" else None
            keep_within_business(table, column, target, ondelete)
    # Afterwards, because checking the new references must still see every row.
    for table in TABLES:
        protect(table)
    _make_keys_unique_in_business()
    for table, columns in LOOKUPS.items():
        allow_lookup(table, *columns)
    # A person who said no is left alone by every business, so all of them can read it.
    op.execute(
        f"CREATE POLICY every_opt_out ON suppressions FOR SELECT TO {APP} "
        f"USING ({CURRENT} IS NOT NULL)"
    )
    _guard_reaching_people()


def downgrade() -> None:
    # The migrating user owns the table, and FORCE would hide every row from it.
    op.execute("ALTER TABLE businesses NO FORCE ROW LEVEL SECURITY")
    businesses = op.get_bind().scalar(sa.text("SELECT count(*) FROM businesses"))
    if businesses and businesses > 1:
        raise RuntimeError("This would mix the data of several businesses, so it was not done.")
    for table in REACHES_PEOPLE:
        op.execute(f"DROP TRIGGER only_with_permission ON {table}")
    op.execute("DROP FUNCTION require_permission_to_reach_people()")
    op.execute("DROP POLICY every_opt_out ON suppressions")
    for table in (*TABLES, "businesses"):
        op.execute(f"DROP POLICY own_business ON {table}")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
    for table in LOOKUPS:
        op.execute(f"DROP POLICY lookup ON {table}")
        op.execute(f"REVOKE ALL ON {table} FROM {LOOKUP}")
    for table in TABLES:
        for column in TABLES[table]:
            op.drop_constraint(op.f(f"fk_{table}_business_id_{column}"), table)
        op.execute(f"REVOKE ALL ON {table} FROM {APP}")
    for table in TABLES:
        # Dropping a column also drops its indexes, unique rules and foreign key.
        op.drop_column(table, "business_id")
    for table, column in UNIQUE_IN_BUSINESS.items():
        op.create_unique_constraint(None, table, [column])
    op.drop_index("ix_suppressions_phone_hash", "suppressions")
    _one_open_invitation("email")
    op.drop_table("businesses")
    op.execute(f"REVOKE ALL ON alembic_version FROM {APP}")
    op.execute(f"REVOKE USAGE ON SCHEMA public FROM {APP}, {LOOKUP}, {OPERATOR}")


def _create_roles() -> None:
    for role in (APP, LOOKUP, OPERATOR):
        op.execute(CREATE_ROLE.format(role=role))
        op.execute(JOIN_ROLE.format(role=role))
    op.execute(f"GRANT USAGE ON SCHEMA public TO {APP}, {LOOKUP}, {OPERATOR}")
    # The health check compares it with the version this code needs.
    op.execute(f"GRANT SELECT ON alembic_version TO {APP}")


def _create_businesses() -> None:
    op.create_table(
        "businesses",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column(
            "may_reach_people", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("created_at", UTC, server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("btrim(name) <> ''", name="name_not_blank"),
    )


def _business_for_existing_rows() -> UUID | None:
    """One business owns everything so far, named as its own playbook introduces it.

    It was set up by whoever runs the deployment, so it may keep reaching people.
    """
    connection = op.get_bind()
    is_filled = " OR ".join(f"EXISTS (SELECT FROM {table})" for table in TABLES)
    if not connection.scalar(sa.text(f"SELECT {is_filled}")):
        return None
    business_id = new_id()
    connection.execute(
        sa.text(
            "INSERT INTO businesses (id, name, may_reach_people) VALUES (:id, coalesce(("
            " SELECT nullif(btrim(spec ->> 'business_name'), '') FROM playbook_versions"
            " ORDER BY created_at DESC LIMIT 1"
            "), 'My business'), true)"
        ),
        {"id": business_id},
    )
    return business_id


def _make_keys_unique_in_business() -> None:
    for table, column in UNIQUE_IN_BUSINESS.items():
        op.drop_constraint(op.f(f"uq_{table}_{column}"), table)
        op.create_unique_constraint(None, table, ["business_id", column])
    op.create_index(None, "suppressions", ["phone_hash"])
    op.drop_index("uq_invitations_one_open", "invitations")
    _one_open_invitation("business_id", "email")


def _one_open_invitation(*columns: str) -> None:
    op.create_index(
        "uq_invitations_one_open",
        "invitations",
        list(columns),
        unique=True,
        postgresql_where=sa.text("accepted_at IS NULL AND revoked_at IS NULL"),
    )


def _guard_reaching_people() -> None:
    enforce_policies("businesses")
    # The app cannot name `may_reach_people` when it adds a business, nor change one afterwards.
    op.execute(f"GRANT SELECT, INSERT (id, name) ON businesses TO {APP}")
    own = f"id = {CURRENT}"
    op.execute(
        f"CREATE POLICY own_business ON businesses TO {APP} USING ({own}) WITH CHECK ({own})"
    )
    op.execute(f"GRANT SELECT (id, may_reach_people) ON businesses TO {LOOKUP}")
    op.execute(f"CREATE POLICY lookup ON businesses FOR SELECT TO {LOOKUP} USING (true)")
    op.execute(f"GRANT SELECT, UPDATE (may_reach_people) ON businesses TO {OPERATOR}")
    op.execute(f"CREATE POLICY operator ON businesses TO {OPERATOR} USING (true)")
    op.execute(REQUIRE_PERMISSION)
    for table, (moment, condition) in REACHES_PEOPLE.items():
        op.execute(
            f"CREATE TRIGGER only_with_permission BEFORE {moment} ON {table} FOR EACH ROW "
            f"{condition} EXECUTE FUNCTION require_permission_to_reach_people()"
        )
