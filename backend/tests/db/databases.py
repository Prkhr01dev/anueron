import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from alembic.config import Config
from sqlalchemy import NullPool, create_engine, make_url, text

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


@contextmanager
def temporary_database() -> Iterator[str]:
    """A new empty database per use, so test runs in parallel cannot affect each other."""
    server = make_url(os.environ["TEST_DATABASE_URL"])
    name = f"{server.database}_{uuid4().hex[:12]}"
    admin = create_engine(server, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    with admin.connect() as connection:
        connection.execute(text(f"CREATE DATABASE {name}"))
    try:
        yield server.set(database=name).render_as_string(hide_password=False)
    finally:
        with admin.connect() as connection:
            connection.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))


def alembic_config(database_url: str) -> Config:
    return Config(ALEMBIC_INI, attributes={"database_url": database_url})
