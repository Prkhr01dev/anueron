import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.sarvam.agents import VoiceAgents
from tests.api.browser_calls.steps import Json
from tests.api.conftest import Headers
from tests.fake_sarvam import (
    ACCOUNT,
    FakeSarvam,
)


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"calls_enabled": True, "spend_cap_paise": 60_000})


@pytest.fixture
def app(settings: Settings, sarvam: FakeSarvam) -> FastAPI:
    app = create_app(settings)
    app.state.voice_agents = VoiceAgents(ACCOUNT, sarvam.transport, sarvam.connect)
    return app


@pytest.fixture
def playbook(api: TestClient, owner: Headers, spec: Json) -> Json:
    """A draft: nothing has to be published to test it."""
    created = api.post("/api/v1/playbooks", json=spec, headers=owner).json()
    return {"playbook_id": created["id"], "version": 1}
