"""One business can never read or change another's rows, whatever the code above asks for."""

import asyncio
from collections.abc import Callable, Iterator
from functools import partial
from typing import Any
from uuid import UUID, uuid4

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.migration import MigrationContext
from alembic.operations import Operations
from psycopg.errors import (
    ForeignKeyViolation,
    InsufficientPrivilege,
    ReadOnlySqlTransaction,
    RestrictViolation,
)
from sqlalchemy import (
    Engine,
    NullPool,
    Table,
    UniqueConstraint,
    create_engine,
    func,
    insert,
    make_url,
    select,
    text,
)
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from sqlalchemy.orm import Session as DbSession

from app.calls.jobs import FIND_OPT_OUT
from app.calls.models import Call, CallSource, CallState, NotCalled
from app.contacts.models import ConsentPurpose
from app.core import tenancy
from app.core.db import create_engine as create_app_engine
from app.core.db import create_session_factory
from app.core.deps import SessionFactory
from app.core.ids import new_id
from app.core.tenancy import across_businesses, acting_for, as_operator
from app.identity.models import Business
from app.identity.repository import business
from app.jobs.models import Job
from app.models import Base
from app.notifications.models import NotificationStatus
from migrations.tenancy import give_to_business
from tests.conftest import BUSINESS_ID, BUSINESS_NAME
from tests.db.databases import alembic_config, temporary_database
from tests.db.world import (
    World,
    act_as,
    add_business,
    build_other_business,
    contact,
    invitation,
    new_utterance,
    product,
    save,
    suppression,
)

# The only table without a `business_id`: it is the business.
WITHOUT_OWNER = {"businesses"}
OWNED = [table for name, table in Base.metadata.tables.items() if name not in WITHOUT_OWNER]
# Written out by hand: whatever is readable without a business must be reviewed here.
READABLE_BY_LOOKUP = {
    "businesses": {"id", "may_reach_people"},
    "sessions": {"business_id", "token_hash"},
    "users": {"business_id", "email"},
    "invitations": {"business_id", "token_hash"},
    "password_resets": {"business_id", "token_hash"},
    "calls": {
        "business_id",
        "nonce_hash",
        "id",
        "direction",
        "provider_attempt_id",
        "interaction_id",
        "source",
        "state",
        "created_at",
        "started_at",
        "cost_paise",
        "contact_id",
        "opt_out",
        "erased_at",
    },
    "contacts": {"business_id", "id", "phone_hash"},
    "usage_events": {"business_id", "created_at", "cost_paise"},
    "phone_lines": {"business_id", "phone_hash"},
    "notifications": {"business_id", "id", "provider_message_id", "status"},
    "jobs": {
        "business_id",
        "id",
        "subject_id",
        "kind",
        "status",
        "run_after",
        "leased_until",
    },
}
READABLE_BY_OPERATOR = {
    "businesses": {"id", "name", "may_reach_people", "plan", "spend_cap_paise", "created_at"}
}
names = pytest.mark.parametrize("table", OWNED, ids=lambda table: table.name)


@pytest.fixture
def other(db: DbSession) -> tuple[UUID, World]:
    made = build_other_business(db)
    db.commit()
    return made


def in_business[T](
    sessions: SessionFactory, business_id: UUID, work: Callable[[AsyncSession], Any]
) -> Any:  # noqa: ANN401 - whatever the statement returns
    async def run() -> Any:  # noqa: ANN401
        async with sessions() as session, session.begin():
            return await work(session)

    with acting_for(business_id):
        return asyncio.run(run())


def test_every_table_belongs_to_a_business_and_has_its_policy(db: DbSession) -> None:
    """A new table that forgets either fails here."""
    protected = {
        row.relname
        for row in db.execute(
            text(
                "SELECT relname FROM pg_class WHERE relnamespace = 'public'::regnamespace"
                " AND relrowsecurity AND relforcerowsecurity"
            )
        )
    }
    assert protected == set(Base.metadata.tables)
    policies = db.execute(
        text(
            "SELECT tablename, permissive, cmd, qual, with_check FROM pg_policies"
            " WHERE policyname = 'own_business' AND roles = '{anueron_app}'"
        )
    ).all()
    own = "= (current_setting('app.business_id'::text))::uuid)"
    assert {row.tablename: (row.permissive, row.cmd) for row in policies} == dict.fromkeys(
        Base.metadata.tables, ("PERMISSIVE", "ALL")
    )
    for row in policies:
        column = "id" if row.tablename in WITHOUT_OWNER else "business_id"
        assert row.qual == row.with_check == f"({column} {own}", row.tablename


@names
def test_every_table_has_a_required_indexed_business(table: Table) -> None:
    assert not table.c.business_id.nullable
    assert {key.target_fullname for key in table.c.business_id.foreign_keys} >= {"businesses.id"}
    first_columns = {next(iter(index.columns)).name for index in table.indexes}
    first_columns |= {
        next(iter(rule.columns)).name
        for rule in table.constraints
        if isinstance(rule, UniqueConstraint)
    }
    assert "business_id" in first_columns


@names
def test_every_reference_also_compares_the_business(table: Table) -> None:
    """A foreign key check ignores policies, so an ID alone could point into another business."""
    pairs = [
        {(key.parent.name, key.target_fullname) for key in rule.elements}
        for rule in table.foreign_key_constraints
    ]
    for pair in pairs:
        for column, target in pair:
            owner, _, name = target.rpartition(".")
            if name == "id" and owner != "businesses":
                assert {(column, target), ("business_id", f"{owner}.business_id")} in pairs


@names
def test_another_business_has_no_rows_here(
    table: Table, session_factory: SessionFactory, other: tuple[UUID, World], db: DbSession
) -> None:
    other_id, _ = other
    # Every table has a row to hide, or this test would prove nothing.
    assert db.scalar(select(func.count()).select_from(table))
    count = select(func.count()).select_from(table)
    seen = in_business(session_factory, BUSINESS_ID, lambda session: session.scalar(count))
    # An opt-out protects the person from everyone, so it is the one row all can read.
    assert seen == (1 if table.name == "suppressions" else 0)
    assert in_business(session_factory, other_id, lambda session: session.scalar(count))


@names
def test_another_business_cannot_change_or_delete_a_row(
    table: Table, session_factory: SessionFactory, other: tuple[UUID, World], db: DbSession
) -> None:
    before = db.execute(table.select().order_by(*table.primary_key)).all()

    async def attack(session: AsyncSession) -> None:
        own = next(iter(table.primary_key.columns))
        for statement in (table.update().values({own: own}), table.delete()):
            try:
                async with session.begin_nested():
                    touched = await session.scalars(statement.returning(own))
                    assert touched.all() == []
            except IntegrityError as refused:
                # Tables that only grow refuse every change, whoever asks.
                assert isinstance(refused.orig, RestrictViolation)

    in_business(session_factory, BUSINESS_ID, attack)
    db.rollback()
    assert db.execute(table.select().order_by(*table.primary_key)).all() == before


def test_a_row_cannot_be_given_to_another_business(
    session_factory: SessionFactory, other: tuple[UUID, World]
) -> None:
    item = product(business_id=other[0])
    with pytest.raises(DBAPIError) as refused:
        in_business(session_factory, BUSINESS_ID, lambda session: _add(session, item))
    assert isinstance(refused.value.orig, InsufficientPrivilege)


def test_a_reference_into_another_business_is_refused(
    session_factory: SessionFactory, other: tuple[UUID, World]
) -> None:
    _, world = other
    for row in (
        world.consent(purpose=ConsentPurpose.AI_CALL),
        new_utterance(world.call, seq=9),
        world.edit(from_version=9),
    ):
        with pytest.raises(IntegrityError) as refused:
            in_business(session_factory, BUSINESS_ID, partial(_add, row=row))
        assert isinstance(refused.value.orig, ForeignKeyViolation)
        assert "business_id" in str(refused.value.orig)


async def _run(session: AsyncSession, statement: str) -> None:
    await session.execute(text(statement))


async def _add(session: AsyncSession, row: Base) -> None:
    session.add(row)
    await session.flush()


@names
def test_without_a_business_nothing_is_readable(
    table: Table, session_factory: SessionFactory, other: tuple[UUID, World]
) -> None:
    async def read() -> None:
        async with session_factory() as session:
            await session.execute(table.select())

    with pytest.raises(DBAPIError, match="invalid input syntax for type uuid"):
        asyncio.run(read())


def test_the_business_ends_with_the_transaction(
    database_url: str, other: tuple[UUID, World]
) -> None:
    """Connections are reused, so nothing may stay behind for the next request."""

    async def run() -> list[str | None]:
        engine = create_app_engine(database_url)
        sessions = create_session_factory(engine)
        seen: list[str | None] = []
        try:
            for business_id in (BUSINESS_ID, other[0]):
                with acting_for(business_id):
                    async with sessions() as session:
                        seen.append((await business(session)).name)
                        await session.rollback()
                        seen.append((await business(session)).name)
            async with engine.connect() as connection:
                state = "SELECT current_user, current_setting('app.business_id', true)"
                role, setting = (await connection.execute(text(state))).one()
                assert role != tenancy.APP_ROLE
                assert not setting
        finally:
            await engine.dispose()
        return seen

    assert asyncio.run(run()) == [BUSINESS_NAME] * 2 + ["Other Traders"] * 2


def test_a_read_only_connection_carries_the_business_too(
    engine: AsyncEngine, other: tuple[UUID, World]
) -> None:
    """The assistant reads this way. The hook belongs to the session, not to the connection."""
    sessions = create_session_factory(engine.execution_options(postgresql_readonly=True))
    name = in_business(sessions, other[0], business)
    assert name.name == "Other Traders"
    with pytest.raises(DBAPIError) as refused:
        in_business(sessions, other[0], partial(_add, row=product()))
    assert isinstance(refused.value.orig, ReadOnlySqlTransaction)


def test_the_roles_have_no_more_rights_than_listed(db: DbSession) -> None:
    roles = db.execute(
        text(
            "SELECT rolname, rolsuper, rolbypassrls, rolcanlogin, rolcreaterole FROM pg_roles"
            " WHERE rolname LIKE 'anueron\\_%' AND rolname = ANY(:names)"
        ),
        {"names": [tenancy.APP_ROLE, tenancy.LOOKUP_ROLE, tenancy.OPERATOR_ROLE]},
    ).all()
    assert len(roles) == 3
    assert not any(value for role in roles for value in role[1:])

    for role, expected in (
        (tenancy.LOOKUP_ROLE, READABLE_BY_LOOKUP),
        (tenancy.OPERATOR_ROLE, READABLE_BY_OPERATOR),
    ):
        granted: dict[str, set[str]] = {}
        columns = db.execute(
            text(
                "SELECT table_name, column_name FROM information_schema.column_privileges"
                " WHERE grantee = :role AND privilege_type = 'SELECT'"
            ),
            {"role": role},
        )
        for table, column in columns:
            granted.setdefault(table, set()).add(column)
        assert granted == expected
    writes = db.execute(
        text(
            "SELECT grantee, table_name, column_name FROM information_schema.column_privileges"
            " WHERE grantee = ANY(:roles) AND privilege_type <> 'SELECT'"
        ),
        {"roles": [tenancy.LOOKUP_ROLE, tenancy.OPERATOR_ROLE]},
    )
    assert {tuple(write) for write in writes} == {
        (tenancy.OPERATOR_ROLE, "businesses", column)
        for column in ("may_reach_people", "plan", "spend_cap_paise")
    }
    truncate = "SELECT has_table_privilege('anueron_app', :name, 'TRUNCATE')"
    assert not any(db.scalar(text(truncate), {"name": name}) for name in Base.metadata.tables)


def test_the_lookup_role_reads_across_and_then_ends(
    session_factory: SessionFactory, other: tuple[UUID, World]
) -> None:
    async def run(session: AsyncSession) -> tuple[int, int, str]:
        count = select(func.count(Business.id))
        async with across_businesses(session):
            everyone = await session.scalar(count) or 0
        return everyone, await session.scalar(count) or 0, (await business(session)).name

    assert in_business(session_factory, BUSINESS_ID, run) == (2, 1, BUSINESS_NAME)


@pytest.mark.parametrize("role", [across_businesses, as_operator])
def test_a_wider_view_cannot_read_what_people_said(
    session_factory: SessionFactory, role: Callable[[AsyncSession], Any]
) -> None:
    async def run(session: AsyncSession) -> None:
        async with role(session):
            await session.execute(text("SELECT text FROM utterances"))

    with pytest.raises(DBAPIError, match="permission denied"):
        in_business(session_factory, BUSINESS_ID, run)


def test_a_business_cannot_give_itself_permission_to_reach_people(
    session_factory: SessionFactory,
) -> None:
    for statement in (
        "UPDATE businesses SET may_reach_people = true",
        "UPDATE businesses SET name = 'Someone Else', may_reach_people = true",
        "INSERT INTO businesses (id, name, may_reach_people)"
        " VALUES (gen_random_uuid(), 'New', true)",
    ):
        with pytest.raises(DBAPIError, match="permission denied"):
            in_business(session_factory, BUSINESS_ID, partial(_run, statement=statement))


def test_a_business_renames_only_itself(
    session_factory: SessionFactory, other: tuple[UUID, World], db: DbSession
) -> None:
    statement = "UPDATE businesses SET name = 'Renamed'"
    in_business(session_factory, BUSINESS_ID, partial(_run, statement=statement))
    names = {row.id: row.name for row in db.execute(select(Business.id, Business.name))}
    assert names[BUSINESS_ID] == "Renamed"
    assert names[other[0]] != "Renamed"


def test_without_permission_the_database_stops_calls_messages_and_lines(db: DbSession) -> None:
    """Even for a superuser, and whatever the code above forgot."""
    allowed, world = build_other_business(db)
    assert save(db, world.new_call(state=CallState.DIALING, started_at=None)).id
    db.commit()
    db.execute(Business.__table__.update().values(may_reach_people=False))  # type: ignore[attr-defined]
    db.commit()
    for row in (
        lambda: world.new_call(state=CallState.DIALING, started_at=None),
        lambda: world.message(status=NotificationStatus.SENDING),
        lambda: world.phone_line(),
    ):
        act_as(db, allowed)
        with pytest.raises(DBAPIError) as refused:
            save(db, row())
        assert isinstance(refused.value.orig, RestrictViolation)
        db.rollback()


def test_two_businesses_may_use_the_same_names_and_know_the_same_person(db: DbSession) -> None:
    for _ in range(2):
        add_business(db)
        save(db, product(name="Washing powder"))
        save(db, contact(phone_hash=b"p" * 32))
        save(db, suppression(phone_hash=b"p" * 32))
        save(db, invitation(email="same@example.test"))


def test_a_new_table_is_protected_by_one_call(db: DbSession) -> None:
    """What the next migration has to do for a table of its own."""
    with Operations.context(MigrationContext.configure(db.connection())) as op:
        op.create_table(
            "notes",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("contact_id", sa.Uuid(), sa.ForeignKey("contacts.id")),
        )
        give_to_business("notes", {"contact_id": "contacts"})
    stranger = save(db, contact()).id
    add_business(db)
    db.execute(text("SET LOCAL ROLE anueron_app"))
    db.execute(text("INSERT INTO notes (id) VALUES (gen_random_uuid())"))
    with pytest.raises(IntegrityError, match="business_id"), db.begin_nested():
        add = text("INSERT INTO notes (id, contact_id) VALUES (gen_random_uuid(), :id)")
        db.execute(add, {"id": stranger})
    assert db.scalar(text("SELECT count(*) FROM notes")) == 1
    act_as(db, BUSINESS_ID)
    assert db.scalar(text("SELECT count(*) FROM notes")) == 0


# The migration on databases that already hold data.

AT_0006 = """
INSERT INTO users (id, email, password_hash, role, is_active)
    VALUES (:user, 'o@example.test', 'x', 'owner', true);
INSERT INTO playbooks (id, key, name) VALUES (:playbook, 'test', 'Test');
INSERT INTO playbook_versions (id, playbook_id, version, revision, spec, published_at,
    published_by)
    VALUES (gen_random_uuid(), :playbook, 1, 1, '{"business_name": "Asha Stores"}', now(), :user);
INSERT INTO audit_events (id, action, entity_type, entity_id, detail, actor_id)
    VALUES (gen_random_uuid(), 'playbook.created', 'playbook', :playbook, '{}', :user);
"""


@pytest.fixture
def before_businesses() -> Iterator[Engine]:
    with temporary_database() as url:
        command.upgrade(alembic_config(url), "0006")
        yield create_engine(url, poolclass=NullPool)


def url_of(engine: Engine) -> str:
    return engine.url.render_as_string(hide_password=False)


def test_the_migration_gives_existing_rows_to_one_business(before_businesses: Engine) -> None:
    """Published versions and audit events refuse every update, and still get their business."""
    ids = {"user": new_id(), "playbook": new_id()}
    with before_businesses.begin() as connection:
        for statement in AT_0006.split(";\n"):
            if statement.strip():
                connection.execute(text(statement), ids)
    config = alembic_config(url_of(before_businesses))
    command.upgrade(config, "0007")

    with before_businesses.connect() as connection:
        [(business_id, name, may_reach_people)] = connection.execute(
            text("SELECT id, name, may_reach_people FROM businesses")
        )
        assert (name, may_reach_people) == ("Asha Stores", True)
        for table in ("users", "playbooks", "playbook_versions", "audit_events"):
            owners = connection.scalars(text(f"SELECT business_id FROM {table}"))  # noqa: S608
            assert owners.all() == [business_id]

    command.downgrade(config, "0006")
    command.upgrade(config, "0007")

    with before_businesses.begin() as connection:
        connection.execute(insert(Business), {"id": new_id(), "name": "Second"})
    with pytest.raises(RuntimeError, match="mix the data"):
        command.downgrade(config, "0006")


def test_an_empty_database_gets_no_business(before_businesses: Engine) -> None:
    command.upgrade(alembic_config(url_of(before_businesses)), "0007")
    with before_businesses.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM businesses")) == 0


@pytest.fixture
def ordinary_login(sync_engine: Engine) -> Iterator[str]:
    """As on the live server: it owns the tables, is no superuser and cannot create roles."""
    login = f"anueron_test_{uuid4().hex[:12]}"
    roles = f"{tenancy.APP_ROLE}, {tenancy.LOOKUP_ROLE}, {tenancy.OPERATOR_ROLE}"
    with sync_engine.begin() as connection:
        connection.execute(text(f"CREATE ROLE {login} LOGIN NOSUPERUSER NOBYPASSRLS"))
        connection.execute(text(f"GRANT {roles} TO {login} WITH INHERIT FALSE"))
    try:
        with temporary_database() as url:
            admin = create_engine(url, poolclass=NullPool)
            with admin.begin() as connection:
                connection.execute(text(f"ALTER SCHEMA public OWNER TO {login}"))
            mine = make_url(url).set(username=login)
            yield mine.render_as_string(hide_password=False)
    finally:
        with sync_engine.begin() as connection:
            connection.execute(text(f"DROP OWNED BY {login}"))
            connection.execute(text(f"DROP ROLE {login}"))


def test_an_ordinary_owner_of_the_tables_is_held_to_every_policy(
    ordinary_login: str, sync_engine: Engine
) -> None:
    config = alembic_config(ordinary_login)
    command.upgrade(config, "head")
    # The rows come from a superuser, so that each table certainly has one to hide.
    admin = make_url(ordinary_login).set(username=sync_engine.url.username)
    with DbSession(create_engine(admin, poolclass=NullPool)) as db, db.begin():
        mine = add_business(db)
        other_id, _ = build_other_business(db)

    # The login itself, which owns every table, without any role taken on.
    options = {"options": f"-c app.business_id={mine}"}
    owner = create_engine(ordinary_login, poolclass=NullPool, connect_args=options)
    with owner.connect() as connection:
        for table in OWNED:
            assert connection.scalar(select(func.count()).select_from(table)) == 0, table.name

    async def through_the_app() -> None:
        engine = create_app_engine(ordinary_login)
        sessions = create_session_factory(engine)
        try:
            for table in OWNED:
                count = select(func.count()).select_from(table)
                with acting_for(mine):
                    async with sessions() as session:
                        hidden = 1 if table.name == "suppressions" else 0
                        assert await session.scalar(count) == hidden, table.name
                with acting_for(other_id):
                    async with sessions() as session:
                        assert await session.scalar(count), table.name
            async with sessions() as session:
                with pytest.raises(DBAPIError, match="uuid"):
                    await session.scalar(select(func.count()).select_from(OWNED[0]))
        finally:
            await engine.dispose()

    asyncio.run(through_the_app())
    with pytest.raises(RuntimeError, match="mix the data"):
        command.downgrade(config, "0006")


def test_calls_from_before_opt_outs_are_searched_too(
    ordinary_login: str, sync_engine: Engine
) -> None:
    """The gate waits for every finished phone call, so each one needs its job."""
    config = alembic_config(ordinary_login)
    command.upgrade(config, "head")
    admin = make_url(ordinary_login).set(username=sync_engine.url.username)
    engine = create_engine(admin, poolclass=NullPool)
    with DbSession(engine) as db, db.begin():
        world = build_other_business(db)[1]
        tested = save(db, world.browser_call(state=CallState.COMPLETED))
        refused = save(
            db,
            world.run_call(
                attempt=2,
                state=CallState.CANCELLED,
                refusal=NotCalled.EARLIER_CALL_UNREAD,
                cost_paise=0,
                started_at=None,
            ),
        )
        unread = [
            each.id
            for each in db.scalars(select(Call).where(Call.state == CallState.COMPLETED))
            if each.source is CallSource.PHONE
        ]
        assert world.call in unread
        assert tested.id not in unread
        refused_id = refused.id
    command.downgrade(config, "0011")
    command.upgrade(config, "0012")
    with DbSession(engine) as db:
        jobs = select(Job.subject_id).where(Job.kind == FIND_OPT_OUT)
        assert sorted(db.scalars(jobs)) == sorted(unread)
        # Only this column: at this revision the table lacks the newer ones.
        refusal = db.scalar(select(Call.refusal).where(Call.id == refused_id))
        assert refusal is NotCalled.SUPPRESSED
