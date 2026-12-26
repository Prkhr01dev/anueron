from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.actions.models import ProposalStatus
from app.commerce.models import Product, StockMovement, StockReason
from app.contacts.models import Contact
from app.core.config import REPO_ROOT, Settings
from app.main import create_app
from app.playbooks.files import read_playbooks
from app.playbooks.models import PlaybookVersion
from tests.api.conftest import Headers
from tests.db.world import new_call, new_proposal, save, user
from tests.fake_sarvam import FakeSarvam
from tests.sample_chat import sent_data, use_fake_models

MESSAGES = "/api/v1/assistant/messages"
CHATS = "/api/v1/assistant/chats"
ASHA_PHONE = "98765 43210"
PEOPLE = f"""name,kind,phone,consent_calling,consent_date,consent_method
Asha Stores,shop,{ASHA_PHONE},true,2026-12-01,form
Asha Traders,dealer,9876500002,true,2026-12-01,form
शर्मा किराना,shop,9876500003,false,,
"""
Json = dict[str, Any]
Say = Callable[..., Json]


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"spend_cap_paise": 60_000})


@pytest.fixture
def app(settings: Settings, sarvam: FakeSarvam) -> FastAPI:
    return use_fake_models(create_app(settings), sarvam)


@pytest.fixture
def say(api: TestClient, sarvam: FakeSarvam, owner: Headers) -> Say:
    """Sends a message, with what the model will write, and returns the reply. One chat each."""
    chats: dict[str, str] = {}

    def send(text: str, *answers: Json, headers: Headers = owner, file: Json | None = None) -> Json:
        if answers:
            sarvam.requests.clear()
            sarvam.chat_answers = list(answers)
        who = str(headers)
        message = {"text": text, "file": file, "chat": chats.get(who)}
        response = api.post(MESSAGES, json=message, headers=headers)
        assert response.status_code == 200, response.text
        reply: Json = response.json()
        chats[who] = reply["chat_id"]
        return reply

    return send


def asked(sarvam: FakeSarvam) -> list[Json]:
    """The data of each request that the model received."""
    return [sent_data(body) for body in sarvam.sent("/chat/completions")]


class Shop:
    """A business with contacts, two playbooks, a product and requests that wait."""

    def __init__(self, api: TestClient, owner: Headers, db: DbSession) -> None:
        self.api, self.owner, self.db = api, owner, db
        specs = read_playbooks(REPO_ROOT / "playbooks")
        self.orders, self.restock = (
            self._playbook(specs[name].model_dump(mode="json", by_alias=True))
            for name in ("order-desk.yaml", "restock-calls.yaml")
        )
        csv = {**owner, "Content-Type": "text/csv"}
        imported = api.post("/api/v1/contacts/import", content=PEOPLE.encode(), headers=csv)
        assert imported.json()["valid_rows"] == 3, imported.text
        self.staff = save(db, user()).id
        self.powder = save(db, Product(name="Washing powder 1 kg", aliases=["surf"], unit="packet"))
        opening = StockMovement(
            product_id=self.powder.id,
            change=40,
            reason=StockReason.OPENING_STOCK,
            imported_by=self.staff,
        )
        save(db, opening)
        db.commit()

    def _playbook(self, spec: Json) -> UUID:
        created = self.api.post("/api/v1/playbooks", json=spec, headers=self.owner).json()
        path = f"/api/v1/playbooks/{created['id']}/publish"
        seen = {"version": 1, "revision": 1}
        assert self.api.post(path, json=seen, headers=self.owner).status_code == 200
        return UUID(created["id"])

    def contact(self, name: str) -> UUID:
        return self.db.scalars(select(Contact.id).where(Contact.name == name)).one()

    def request(
        self, name: str, status: ProposalStatus = ProposalStatus.READY, approve: str = "manager"
    ) -> UUID:
        """An order that this contact asked for in a call and that waits for a decision."""
        version = self.db.scalars(
            select(PlaybookVersion).where(PlaybookVersion.playbook_id == self.orders)
        ).one()
        rule = {"use": "create_order", "from": "items", "approve": approve}
        call = save(
            self.db,
            new_call(
                version.id,
                playbook_spec=version.spec | {"actions": [rule]},
                contact_id=self.contact(name),
            ),
        )
        payload: Json = {"items": [{"product_id": str(self.powder.id), "quantity": 10}]}
        proposal = new_proposal(call.id, status, original_payload=payload, payload=payload)
        saved = save(self.db, proposal).id
        self.db.commit()
        return saved


@pytest.fixture
def shop(api: TestClient, owner: Headers, db: DbSession) -> Shop:
    return Shop(api, owner, db)
