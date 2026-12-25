import hashlib
import secrets
from base64 import b64encode
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session as DbSession

from app.audit.models import AuditEvent
from app.core.config import Settings
from app.core.roles import Role
from app.identity.models import Session, User
from app.main import create_app
from app.playbooks.files import read_playbooks
from tests.db.world import save

ORIGIN = "https://anueron.test"
ENCRYPTION_KEY, HASH_KEY = b"e" * 32, b"h" * 32
VOICE_TOKEN = "voice-agent-token-for-tests-only-0001"
DATA = Path(__file__).parents[1] / "data"

Headers = dict[str, str]
SignIn = Callable[..., Headers]
Audit = Callable[[], list[tuple[str, dict[str, Any]]]]


@pytest.fixture
def settings(sync_engine: Engine, tmp_path: Path) -> Settings:
    """As a fresh install has them: no Sarvam keys and calls switched off."""
    return Settings(
        database_url=sync_engine.url.render_as_string(hide_password=False),
        app_origin=ORIGIN,
        phone_encryption_key=b64encode(ENCRYPTION_KEY).decode(),
        phone_hash_key=b64encode(HASH_KEY).decode(),
        voice_tool_token=VOICE_TOKEN,
        data_dir=tmp_path,
        web_dir=tmp_path / "web",
    )


@pytest.fixture
def app(settings: Settings) -> FastAPI:
    return create_app(settings)


@pytest.fixture
def api(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN}) as client:
        yield client


@pytest.fixture
def sign_in(sync_engine: Engine) -> SignIn:
    """Opens a session for the user with this role and returns the headers that use it."""

    def create(role: Role, *, expires_in: timedelta = timedelta(hours=1)) -> Headers:
        token, email = secrets.token_urlsafe(), f"{role}@example.test"
        with DbSession(sync_engine) as session, session.begin():
            user = session.scalar(select(User).where(User.email == email))
            if user is None:
                user = save(session, User(email=email, password_hash="unused", role=role))
            session.add(
                Session(
                    token_hash=hashlib.sha256(token.encode()).digest(),
                    user_id=user.id,
                    expires_at=datetime.now(UTC) + expires_in,
                )
            )
        return {"Cookie": f"anueron_session={token}"}

    return create


@pytest.fixture
def owner(sign_in: SignIn) -> Headers:
    return sign_in(Role.OWNER)


@pytest.fixture
def manager(sign_in: SignIn) -> Headers:
    return sign_in(Role.MANAGER)


@pytest.fixture
def audit(sync_engine: Engine) -> Audit:
    """Every audit event so far, as (action, detail)."""

    def read() -> list[tuple[str, dict[str, Any]]]:
        with sync_engine.connect() as connection:
            rows = connection.execute(select(AuditEvent.action, AuditEvent.detail))
            return [(row.action, row.detail) for row in rows]

    return read


@pytest.fixture
def spec() -> dict[str, Any]:
    """The fourth playbook, as an API request body."""
    [playbook] = read_playbooks(DATA).values()
    return playbook.model_dump(mode="json", by_alias=True)
