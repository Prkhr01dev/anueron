from collections.abc import Iterator
from uuid import UUID

import pytest
from alembic import command
from sqlalchemy import Engine, NullPool, create_engine, insert, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.db import create_session_factory
from app.identity.models import Business
from app.models import Base
from tests.db.databases import alembic_config, temporary_database

BUSINESS_ID = UUID("01900000-0000-7000-8000-000000000001")
BUSINESS_NAME = "Test Traders"


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    with temporary_database() as url:
        command.upgrade(alembic_config(url), "head")
        yield url


@pytest.fixture
def sync_engine(database_url: str) -> Iterator[Engine]:
    """Emptied after each test, so tests may commit as real requests do."""
    # It connects as the superuser, which no policy stops, so its rows need a business given here.
    options = {"options": f"-c app.business_id={BUSINESS_ID}"}
    engine = create_engine(database_url, poolclass=NullPool, connect_args=options)
    with engine.begin() as connection:
        business = {
            "id": BUSINESS_ID,
            "name": BUSINESS_NAME,
            "may_reach_people": True,
            "plan": "full",
        }
        connection.execute(insert(Business).values(business))
    yield engine
    with engine.begin() as connection:
        # Append-only triggers also reject TRUNCATE; replica mode skips them for this cleanup.
        connection.execute(text("SET LOCAL session_replication_role = replica"))
        connection.execute(text(f"TRUNCATE {', '.join(Base.metadata.tables)}"))


@pytest.fixture
def engine(sync_engine: Engine) -> AsyncEngine:
    # Without a pool no connection outlives its event loop, whichever loop a test runs in.
    return create_async_engine(sync_engine.url, poolclass=NullPool)


@pytest.fixture
def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return create_session_factory(engine)
