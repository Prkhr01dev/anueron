import asyncio
from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session as DbSession

from app.contacts.models import ConsentPurpose, ContactKind
from app.core.config import Settings
from app.core.deps import SessionFactory
from app.core.phone import seal_phone
from app.jobs.runner import run_next
from app.main import create_app
from app.runs.dialing import Dialer
from app.sarvam.agents import VoiceAgents
from tests.api.conftest import Headers
from tests.api.runs.steps import NOON, OUR_NUMBER, AddPerson, Json, Runs, Work
from tests.db.world import consent, contact, save, suppression
from tests.fake_sarvam import ACCOUNT, FakeSarvam


@pytest.fixture
def settings(settings: Settings) -> Settings:
    """Everything a phone call needs. Tests switch parts of it off."""
    return settings.model_copy(
        update={
            "calls_enabled": True,
            "outbound_number_declared": True,
            "spend_cap_paise": 60_000,
            "sarvam_api_key": ACCOUNT.speech_key,
            "sarvam_agents_api_key": ACCOUNT.agents_key,
            "sarvam_org_id": ACCOUNT.org_id,
            "sarvam_workspace_id": ACCOUNT.workspace_id,
            "sarvam_agent_id": ACCOUNT.agent_id,
            "sarvam_agent_version": ACCOUNT.agent_version,
            "sarvam_connection_id": "connection",
            "sarvam_phone_number": OUR_NUMBER,
            "sarvam_webhook_secret": SecretStr("not-used-by-outgoing-calls"),
        }
    )


@pytest.fixture
def app(settings: Settings, sarvam: FakeSarvam) -> FastAPI:
    app = create_app(settings)
    app.state.voice_agents = VoiceAgents(ACCOUNT, sarvam.transport, sarvam.connect)
    return app


@pytest.fixture
def playbook(api: TestClient, owner: Headers, spec: Json) -> Json:
    """Published, for calls we make."""
    body = spec | {"key": "outgoing", "direction": "outbound"}
    created = api.post("/api/v1/playbooks", json=body, headers=owner).json()
    seen = {"version": 1, "revision": 1}
    path = f"/api/v1/playbooks/{created['id']}/publish"
    assert api.post(path, json=seen, headers=owner).status_code == 200
    return body | {"id": created["id"]}


@pytest.fixture
def add_person(db: DbSession, settings: Settings) -> AddPerson:
    """Someone who agreed to calls, unless told otherwise."""
    numbers = iter(range(9_100_000_000, 9_100_001_000))

    def add(
        name: str = "Shop",
        *,
        agreed: bool = True,
        suppressed: bool = False,
        kind: ContactKind = ContactKind.SHOP,
    ) -> UUID:
        phone = seal_phone(f"+91{next(numbers)}", settings)
        person = save(
            db,
            contact(
                name=name,
                kind=kind,
                phone_encrypted=phone.encrypted,
                phone_hash=phone.hash,
                phone_last4=phone.last4,
            ),
        )
        if agreed:
            save(db, consent(person.id, purpose=ConsentPurpose.AI_CALL))
        if suppressed:
            save(db, suppression(phone_hash=phone.hash))
        db.commit()
        return person.id

    return add


@pytest.fixture
def runs(api: TestClient, owner: Headers, playbook: Json) -> Runs:
    return Runs(api, owner, playbook)


@pytest.fixture
def work(session_factory: SessionFactory, settings: Settings, sarvam: FakeSarvam) -> Work:
    """Runs one due job as the worker does, at a time of our choosing."""

    def run(now: datetime = NOON, **changes: object) -> bool:
        agents = VoiceAgents(ACCOUNT, sarvam.transport)
        changed = settings.model_copy(update=changes)
        clock: Callable[[], datetime] = lambda: now.astimezone(UTC)  # noqa: E731
        kinds = Dialer(session_factory, agents, changed, clock).kinds
        return asyncio.run(run_next(session_factory, kinds))

    return run
