import time
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from app import health
from app.core.config import Settings
from app.main import create_app
from tests.api.conftest import ORIGIN

PATH = "/api/v1/health"


def assert_not_ready(client: TestClient) -> None:
    response = client.get(PATH)
    assert response.status_code == 503
    error = response.json()["error"]
    assert (error["code"], error["message"]) == ("unavailable", "Not ready.")


@pytest.fixture
def versions(sync_engine: Engine) -> Iterator[Engine]:
    """Puts back what a test did to the table that records the applied migrations."""
    with sync_engine.connect() as connection:
        applied = connection.scalars(text("SELECT version_num FROM alembic_version")).all()
    yield sync_engine
    with sync_engine.begin() as connection:
        connection.execute(text("DELETE FROM alembic_version"))
        for version in applied:
            connection.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": version})


def test_a_migrated_database_is_healthy(api: TestClient) -> None:
    response = api.get(PATH)
    assert (response.status_code, response.json()) == (200, {"status": "ok"})


@pytest.mark.parametrize(
    "change", ["UPDATE alembic_version SET version_num = '0001'", "DELETE FROM alembic_version"]
)
def test_an_old_or_empty_schema_is_not(api: TestClient, versions: Engine, change: str) -> None:
    with versions.begin() as connection:
        connection.execute(text(change))
    assert_not_ready(api)


def test_an_unreachable_database_is_not(settings: Settings) -> None:
    unreachable = settings.model_copy(
        update={"database_url": type(settings.database_url)("postgresql+psycopg://x@127.0.0.1:1/x")}
    )
    with TestClient(create_app(unreachable), base_url=ORIGIN) as client:
        assert_not_ready(client)


def test_a_database_that_hangs_is_not(
    api: TestClient, versions: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(health, "TIMEOUT_SECONDS", 0.2)
    with versions.begin() as connection:
        connection.execute(text("LOCK TABLE alembic_version"))
        started = time.monotonic()
        assert_not_ready(api)
    assert time.monotonic() - started < 2


def test_the_log_says_why(
    api: TestClient, versions: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    with versions.begin() as connection:
        connection.execute(text("DELETE FROM alembic_version"))
    assert_not_ready(api)
    assert "health.failed" in caplog.text
