from collections.abc import Iterator

import pytest
from alembic import command
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, NullPool, create_engine, text

from app.models import Base
from tests.db.databases import alembic_config, temporary_database

CATALOG = """
SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) FROM pg_constraint
WHERE connamespace = 'public'::regnamespace AND conrelid::regclass::text <> 'alembic_version'
UNION ALL
SELECT tablename, indexname, indexdef FROM pg_indexes
WHERE schemaname = 'public' AND tablename <> 'alembic_version'
UNION ALL
SELECT table_name, column_name,
    concat_ws(' ', data_type, is_nullable, column_default, generation_expression)
FROM information_schema.columns
WHERE table_schema = 'public' AND table_name <> 'alembic_version'
"""
TRIGGERS_AND_FUNCTIONS = """
SELECT tgrelid::regclass::text, pg_get_triggerdef(oid) FROM pg_trigger WHERE NOT tgisinternal
UNION ALL
SELECT 'function', proname FROM pg_proc WHERE pronamespace = 'public'::regnamespace
"""


@pytest.fixture
def empty_engine() -> Iterator[Engine]:
    with temporary_database() as url:
        yield create_engine(url, poolclass=NullPool)


def read(engine: Engine, *queries: str) -> set[tuple[str, ...]]:
    with engine.connect() as connection:
        return {tuple(row) for query in queries for row in connection.execute(text(query))}


def test_every_revision_upgrades_downgrades_and_upgrades(empty_engine: Engine) -> None:
    config = alembic_config(empty_engine.url.render_as_string(hide_password=False))
    revisions = list(ScriptDirectory.from_config(config).walk_revisions())

    for _ in revisions:
        before = read(empty_engine, CATALOG, TRIGGERS_AND_FUNCTIONS)
        command.upgrade(config, "+1")
        after = read(empty_engine, CATALOG, TRIGGERS_AND_FUNCTIONS)
        assert after != before

        command.downgrade(config, "-1")
        assert read(empty_engine, CATALOG, TRIGGERS_AND_FUNCTIONS) == before

        command.upgrade(config, "+1")
        assert read(empty_engine, CATALOG, TRIGGERS_AND_FUNCTIONS) == after


def test_models_match_migration(sync_engine: Engine, empty_engine: Engine) -> None:
    command.check(alembic_config(sync_engine.url.render_as_string(hide_password=False)))

    # Alembic does not compare CHECK constraints or index predicates, so compare the catalogs too.
    Base.metadata.create_all(empty_engine)
    assert read(sync_engine, CATALOG) == read(empty_engine, CATALOG)
