from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session as DbSession

from app.actions.models import Decision, ProposalStatus
from app.calls.models import CallState
from app.commerce.models import Order, OrderLine, StockMovement, StockReason
from app.contacts.models import Consent, ConsentPurpose, Contact
from app.core.schemas import IST
from app.notifications.models import Notification, NotificationStatus
from app.playbooks.models import Playbook, PlaybookVersion
from tests.api.conftest import Headers
from tests.db.world import (
    contact,
    new_approval,
    new_call,
    new_proposal,
    product,
    save,
    suppression,
    user,
)

FIRST, LAST = date(2026, 12, 18), date(2026, 12, 20)
NOON = datetime(2026, 12, 20, 12, tzinfo=IST)
DAY = timedelta(days=1)
Json = dict[str, Any]
Get = Callable[..., Json]
Count = Callable[..., int]


class Shop:
    """A business to put calls, requests and orders into. All of them at noon on the last day."""

    def __init__(self, db: DbSession) -> None:
        self.db = db
        self.owner = save(db, user()).id
        self.playbook, self.version = self.new_playbook("Order desk")
        self.item = self.product("Soap", "piece")

    def new_playbook(self, name: str) -> tuple[UUID, UUID]:
        playbook = save(self.db, Playbook(key=name.lower().replace(" ", "-"), name=name)).id
        version = PlaybookVersion(playbook_id=playbook, version=1, spec={})
        return playbook, save(self.db, version).id

    def product(self, name: str, unit: str, stock: int = 100) -> UUID:
        item = save(self.db, product(name=name, unit=unit)).id
        if stock:
            opening = StockReason.OPENING_STOCK
            movement = StockMovement(
                product_id=item, change=stock, reason=opening, imported_by=self.owner
            )
            save(self.db, movement)
        return item

    def person(self, name: str = "Asha Stores", **changes: object) -> UUID:
        return save(self.db, contact(name=name, **changes)).id

    def call(self, state: CallState = CallState.COMPLETED, **changes: object) -> UUID:
        defaults: Json = {
            "started_at": NOON,
            "state": state,
            "playbook_spec": {"name": "Any", "actions": []},
        }
        version = changes.pop("version", self.version)
        assert isinstance(version, UUID)
        return save(self.db, new_call(version, **defaults | changes)).id

    def request(self, status: ProposalStatus, call: UUID | None = None, **changes: object) -> UUID:
        return save(self.db, new_proposal(call or self.call(), status, **changes)).id

    def approve(self, call: UUID | None = None, action: str = "create_order") -> UUID:
        proposal = self.request(ProposalStatus.APPROVED, call, action=action)
        return save(self.db, new_approval(proposal, Decision.APPROVED, self.owner)).id

    def order(
        self,
        at: datetime = NOON,
        call: UUID | None = None,
        quantity: int = 1,
        item: UUID | None = None,
        unit: str = "piece",
    ) -> UUID:
        """As an approval makes it: the order, its line, and what it takes from the stock."""
        approval = self.approve(call)
        item = item or self.item
        order = save(self.db, Order(approval_id=approval, created_at=at)).id
        line = {"product_id": item, "quantity": quantity, "unit": unit}
        save(self.db, OrderLine(order_id=order, **line))
        movement = StockMovement(
            product_id=item,
            change=-quantity,
            reason=StockReason.ORDER,
            approval_id=approval,
            created_at=at,
        )
        save(self.db, movement)
        return approval

    def order_by(self, person: UUID, *days_ago: int, first: datetime = NOON) -> None:
        for days in days_ago:
            at = first - days * DAY
            self.order(at=at, call=self.call(started_at=at, contact_id=person))

    def consent(self, person: UUID) -> None:
        purpose = ConsentPurpose.AI_CALL
        given = Consent(contact_id=person, purpose=purpose, method="form", granted_at=NOON)
        save(self.db, given)

    def stop(self, person: UUID, at: datetime = NOON) -> None:
        phone_hash = self.db.get_one(Contact, person).phone_hash
        save(self.db, suppression(phone_hash=phone_hash, created_at=at))

    def message(self, approval: UUID, status: NotificationStatus, template: str = "order") -> None:
        is_problem = status in (NotificationStatus.FAILED, NotificationStatus.UNKNOWN)
        message = Notification(
            approval_id=approval,
            recipient_id=self.person(),
            template=template,
            language="en-IN",
            parameters=[],
            body="Order",
            status=status,
            reason="no_consent" if is_problem else None,
        )
        save(self.db, message)


@pytest.fixture
def shop(db: DbSession) -> Shop:
    return Shop(db)


@pytest.fixture
def get(api: TestClient, manager: Headers, db: DbSession) -> Get:
    """Reads a section or a list for the period."""

    def read(path: str = "analytics", headers: Headers = manager, **query: object) -> Json:
        db.commit()
        params = {"from": str(FIRST), "to": str(LAST)} | query
        response = api.get(f"/api/v1/{path}", params=params, headers=headers)
        assert response.status_code == 200, response.text
        body: Json = response.json()
        return body

    return read


@pytest.fixture
def count(api: TestClient, manager: Headers, db: DbSession) -> Count:
    """How many rows a list has. Only with the filters that are given."""

    def rows(path: str, **query: object) -> int:
        db.commit()
        params: Json = {"limit": 100} | query
        response = api.get(f"/api/v1/{path}", params=params, headers=manager)
        assert response.status_code == 200, response.text
        return len(response.json()["items"])

    return rows
