import asyncio

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session as DbSession

from app.calls.jobs import call_jobs
from app.commerce.models import StockMovement, StockReason
from app.core.config import Settings
from app.core.deps import SessionFactory
from app.evidence.jobs import EvidenceJobs
from app.jobs.runner import run_next
from app.main import create_app
from app.registry import ITEMS, all_actions
from app.sarvam.agents import VoiceAgents
from app.sarvam.chat import LanguageModels
from app.sarvam.speech import SpeechToText
from app.sarvam.usage import Spending
from tests.api.conftest import Headers
from tests.api.test_incoming_calls import SECRET
from tests.api.whole_calls.shop import STOCK, Shop, Work, write_values
from tests.db.world import product, save, user
from tests.fake_sarvam import ACCOUNT, FakeSarvam


@pytest.fixture
def settings(settings: Settings) -> Settings:
    changes = {"calls_enabled": True, "spend_cap_paise": 60_000, "sarvam_webhook_secret": SECRET}
    return settings.model_copy(update=changes)


@pytest.fixture
def app(settings: Settings, sarvam: FakeSarvam) -> FastAPI:
    app = create_app(settings)
    app.state.voice_agents = VoiceAgents(ACCOUNT, sarvam.transport, sarvam.connect)
    return app


@pytest.fixture
def shop(api: TestClient, owner: Headers, db: DbSession, sarvam: FakeSarvam) -> Shop:
    """Sells one thing that is there, one that has run out, and two kinds of soap."""
    staff = save(db, user()).id
    powder = save(db, product(name="Washing powder 1 kg", aliases=["वॉशिंग पाउडर"])).id
    opening = {"change": STOCK, "reason": StockReason.OPENING_STOCK, "imported_by": staff}
    save(db, StockMovement(product_id=powder, **opening))
    for name in ("Wool shawl", "Soap red", "Soap blue"):
        save(db, product(name=name, unit="piece"))
    db.commit()
    sarvam.chat = write_values
    return Shop(api, owner, db, sarvam, powder)


@pytest.fixture
def work(session_factory: SessionFactory, settings: Settings, sarvam: FakeSarvam) -> Work:
    """The worker, from the recording to the requests. Names and opt-outs have their own tests."""

    def run() -> None:
        models = LanguageModels(
            ACCOUNT,
            Spending(session_factory, settings.spend_caps),
            chat_model=settings.chat_model,
            decision_model=settings.decision_model,
            transport=sarvam.transport,
        )
        kinds = {
            **call_jobs(
                session_factory,
                VoiceAgents(ACCOUNT, sarvam.transport),
                SpeechToText(ACCOUNT, settings.speech_model, sarvam.transport),
                settings.data_dir,
            ),
            **EvidenceJobs(
                session_factory, models, all_actions(), ITEMS, settings.evidence_threshold
            ).kinds,
        }

        async def run_all() -> None:
            while await run_next(session_factory, kinds):
                pass

        asyncio.run(run_all())

    return run
