"""The made-up shop that the consultant's 20 fixed questions are about (eval/consultant*.json).

Counts differ from day to day, so a reply for the wrong day does not look right.
"""

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.actions.models import ProposalStatus
from app.calls.models import CallState
from app.commerce.models import Product, StockMovement, StockReason
from app.contacts.models import Contact
from app.core.config import REPO_ROOT
from app.core.schemas import IST
from app.evidence.models import ValueEvidence, ValueStatus
from app.playbooks.files import read_playbooks
from app.playbooks.models import PlaybookVersion
from tests.api.conftest import Headers
from tests.db.world import new_call, new_proposal, new_utterance, new_value, save, user

PEOPLE = """name,kind,phone,consent_calling,consent_date,consent_method
Asha Stores,shop,9876500001,true,2026-12-01,form
Asha Traders,dealer,9876500002,true,2026-12-01,form
Lakshmi Agencies,dealer,9876500004,true,2026-12-01,form
शर्मा किराना,shop,9876500003,false,,
"""
STOCK = [
    ("Washing powder 1 kg", "वॉशिंग पाउडर", "packet", 60),
    ("Soap bar", "साबुन", "piece", 75),
    ("Floor cleaner 1 L", "फ्लोर क्लीनर", "bottle", 12),
]
SCORES = [(5, "Just right"), (4, "Just right"), (4, "Too strong"), (5, "Just right")]
SCORES += [(3, "Too strong")]


class ConsultantShop:
    def __init__(self, api: TestClient, owner: Headers, db: DbSession) -> None:
        self.api, self.owner, self.db = api, owner, db
        csv = {**owner, "Content-Type": "text/csv"}
        people = api.post("/api/v1/contacts/import", content=PEOPLE.encode(), headers=csv)
        assert people.json()["valid_rows"] == 4, people.text
        self.staff = save(db, user()).id
        self.products = [self._product(*row) for row in STOCK]
        self.orders = self._publish("order-desk.yaml")
        self.feedback = self._publish("product-feedback.yaml")
        self._calls()
        self._requests()

    def _product(self, name: str, alias: str, unit: str, stock: int) -> UUID:
        product = save(self.db, Product(name=name, aliases=[alias], unit=unit)).id
        opening = StockMovement(
            product_id=product,
            change=stock,
            reason=StockReason.OPENING_STOCK,
            imported_by=self.staff,
        )
        save(self.db, opening)
        self.db.commit()
        return product

    def _publish(self, file: str) -> PlaybookVersion:
        spec = read_playbooks(REPO_ROOT / "playbooks")[file].model_dump(mode="json", by_alias=True)
        created = self.api.post("/api/v1/playbooks", json=spec, headers=self.owner).json()
        path = f"/api/v1/playbooks/{created['id']}/publish"
        seen = {"version": 1, "revision": 1}
        assert self.api.post(path, json=seen, headers=self.owner).status_code == 200
        versions = select(PlaybookVersion).where(PlaybookVersion.playbook_id == UUID(created["id"]))
        return self.db.scalars(versions).one()

    def _call(self, version: PlaybookVersion, days_ago: int = 0, **changes: object) -> UUID:
        at = datetime.now(IST) - timedelta(days=days_ago)
        row = new_call(version.id, playbook_spec=version.spec, started_at=at, **changes)
        return save(self.db, row).id

    def _calls(self) -> None:
        """Beside the six calls with a request: today, yesterday, four and twenty days ago."""
        for state, days_ago, count in [
            (CallState.ENDED_EARLY, 1, 1),
            (CallState.COMPLETED, 1, 2),
            (CallState.COMPLETED, 4, 4),
            (CallState.COMPLETED, 20, 6),
        ]:
            for _ in range(count):
                self._call(self.orders, days_ago, state=state)
        for score, fragrance in SCORES:
            call = self._call(self.feedback, 0)
            self._heard(call, [("cleaning_score", score), ("fragrance", fragrance)])
        self.db.commit()

    def _heard(self, call: UUID, answers: Sequence[tuple[str, object]]) -> None:
        for seq, (key, value) in enumerate(answers):
            answer = save(self.db, new_value(call, field_key=key, value=value))
            heard = save(self.db, new_utterance(call, seq=seq, text=str(value)))
            evidence = {"field_value_id": answer.id, "utterance_id": heard.id, "call_id": call}
            save(self.db, ValueEvidence(**evidence))
            answer.confirmed_by_utterance_id = heard.id
            answer.status = ValueStatus.VERIFIED

    def _requests(self) -> None:
        powder, _, cleaner = self.products
        waiting = [("शर्मा किराना", powder, 5), ("Asha Traders", cleaner, 1)]
        waiting += [("Lakshmi Agencies", powder, 20), ("Asha Stores", cleaner, 2)]
        for index, (name, product, quantity) in enumerate(waiting):
            # Two of these callers hung up before the end.
            self._request(name, product, quantity, early=index < 2)
        for name, product, quantity in [("Asha Stores", powder, 10), ("Asha Traders", powder, 15)]:
            url = f"/api/v1/proposals/{self._request(name, product, quantity)}/approve"
            done = self.api.post(url, json={"version": 1}, headers=self.owner)
            assert done.status_code == 200, done.text

    def _request(self, name: str, product: UUID, quantity: int, *, early: bool = False) -> UUID:
        person = self.db.scalars(select(Contact.id).where(Contact.name == name)).one()
        state = CallState.ENDED_EARLY if early else CallState.COMPLETED
        call = self._call(self.orders, contact_id=person, state=state)
        payload: dict[str, Any] = {"items": [{"product_id": str(product), "quantity": quantity}]}
        request = new_proposal(
            call, ProposalStatus.READY, original_payload=payload, payload=payload
        )
        saved = save(self.db, request).id
        self.db.commit()
        return saved
