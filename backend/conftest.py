from collections.abc import Iterator

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.config import Settings
from tests.fake_sarvam import FakeSarvam, fake_sarvam

# The developer's own .env may hold real keys, so no test may read it.
Settings.model_config["env_file"] = None


@pytest.fixture
def sarvam() -> Iterator[FakeSarvam]:
    with fake_sarvam() as fake:
        yield fake


@pytest.fixture
def db(sync_engine: Engine) -> Iterator[Session]:
    with Session(sync_engine, expire_on_commit=False) as session:
        yield session
