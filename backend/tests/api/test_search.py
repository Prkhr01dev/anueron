from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.orm import Session as DbSession

from app.actions.models import Decision, ProposalStatus
from app.calls.models import Call, CallSource
from app.commerce.models import Order, OrderLine, Product
from app.contacts.models import Contact, ContactKind, Suppression
from app.core.ids import new_id
from app.notifications.models import Notification, NotificationStatus
from app.playbooks.models import Playbook, PlaybookVersion
from tests.api.conftest import Headers
from tests.db.world import (
    NOW,
    contact,
    new_approval,
    new_call,
    new_proposal,
    product,
    save,
    user,
)

SPEC = {"name": "Order desk"}
ORDER: dict[str, object] = {"items": []}
Names = Callable[..., list[str]]
# In India, 26 December has begun although it is still the 25th in UTC.
LATE = datetime(2026, 12, 25, 19, 0, tzinfo=UTC)


@pytest.fixture
def names(api: TestClient, manager: Headers) -> Names:
    def get(path: str, field: str, **query: object) -> list[str]:
        response = api.get(f"/api/v1/{path}", headers=manager, params=query)
        assert response.status_code == 200, response.text
        items: list[dict[str, Any]] = response.json()["items"]
        return sorted(item[field] for item in items)

    return get


@pytest.fixture
def api_statements(app: FastAPI, api: TestClient) -> list[str]:
    """Every SQL statement that the API runs."""
    statements: list[str] = []

    def note(_: object, __: object, statement: str, *___: object) -> None:
        statements.append(statement.replace("\n", " "))

    event.listen(app.state.session_factory.kw["bind"].sync_engine, "before_cursor_execute", note)
    return statements


@pytest.fixture(autouse=True)
def shops(db: DbSession) -> None:
    staff = save(db, user()).id
    book = save(db, Playbook(key="order-desk", name="Order desk")).id
    version = save(db, PlaybookVersion(playbook_id=book, version=1, spec={})).id
    surf = save(db, product(name="Washing powder 1 kg", aliases=["सर्फ", "surf"])).id
    soap = save(db, product(name="Soap 100% pure")).id
    for name, last4, item, status, at in (
        ("Asha Stores", "0101", surf, ProposalStatus.APPROVED, NOW),
        ("शर्मा किराना", "0102", soap, ProposalStatus.APPROVED, LATE),
        ("Gupta General", "0103", surf, ProposalStatus.READY, NOW),
        ("Verma Mart", "0104", surf, ProposalStatus.NEEDS_REVIEW, NOW),
    ):
        shop = save(db, contact(name=name, phone_last4=last4)).id
        call = save(
            db,
            new_call(
                version, contact_id=shop, playbook_spec=SPEC, started_at=NOW - timedelta(hours=1)
            ),
        ).id
        proposal = save(db, new_proposal(call, status, original_payload=ORDER, payload=ORDER)).id
        if status is ProposalStatus.APPROVED:
            approval = save(db, new_approval(proposal, Decision.APPROVED, staff)).id
            order = save(db, Order(approval_id=approval, created_at=at)).id
            save(db, OrderLine(order_id=order, product_id=item, quantity=1, unit="packet"))
    db.commit()


@pytest.mark.parametrize(
    ("q", "found"),
    [
        ("asha", ["Asha Stores"]),
        ("किराना", ["शर्मा किराना"]),
        ("0103", ["Gupta General"]),
        ("%", []),
        ("_", []),
        ("nobody", []),
    ],
)
def test_contacts_are_found_by_name_or_last_digits(names: Names, q: str, found: list[str]) -> None:
    assert names("contacts", "name", q=q) == found


@pytest.mark.parametrize(
    ("q", "found"),
    [
        ("SURF", ["Washing powder 1 kg"]),
        ("सर्फ", ["Washing powder 1 kg"]),
        ("0%", ["Soap 100% pure"]),
    ],
)
def test_products_are_found_by_name_or_alias(names: Names, q: str, found: list[str]) -> None:
    assert names("products", "name", q=q) == found


def test_orders_are_found_by_shop_product_and_day(names: Names) -> None:
    assert names("orders", "contact_name", q="gupta") == []
    assert names("orders", "contact_name", q="asha") == ["Asha Stores"]
    assert names("orders", "contact_name", q="soap") == ["शर्मा किराना"]
    assert names("orders", "contact_name", date="2026-12-25") == ["Asha Stores"]
    assert names("orders", "contact_name", date="2026-12-26") == ["शर्मा किराना"]


def test_calls_are_found_by_their_contact(api: TestClient, manager: Headers, names: Names) -> None:
    [asha] = api.get("/api/v1/contacts", headers=manager, params={"q": "asha"}).json()["items"]
    assert names("calls", "contact_name", contact=asha["id"]) == ["Asha Stores"]
    [call] = api.get("/api/v1/calls", headers=manager, params={"contact": asha["id"]}).json()[
        "items"
    ]
    assert (
        api.get(f"/api/v1/calls/{call['id']}", headers=manager).json()["contact_id"] == (asha["id"])
    )


def test_open_proposals_are_listed_and_counted(
    api: TestClient, manager: Headers, names: Names
) -> None:
    assert names("proposals", "contact_name", is_open=True) == ["Gupta General", "Verma Mart"]
    assert names("proposals", "contact_name", is_open=False) == ["Asha Stores", "शर्मा किराना"]
    assert names("proposals", "contact_name", q="verma") == ["Verma Mart"]
    counts = api.get("/api/v1/proposals/open", headers=manager).json()
    assert (counts["count"], counts["ready"], counts["needs_review"]) == (2, 1, 1)
    [shown] = api.get("/api/v1/proposals", headers=manager, params={"q": "verma"}).json()["items"]
    assert shown["summary"] is None, "an order without items cannot be described"
    assert shown["approver"] == "owner"
    assert shown["call_started_at"] == "2026-12-25T05:30:00Z"


def test_orders_are_found_by_another_name_of_a_product(names: Names) -> None:
    assert names("orders", "contact_name", q="सर्फ") == ["Asha Stores"]


def test_requests_are_found_by_what_they_ask_for(names: Names, db: DbSession) -> None:
    version = db.scalars(select(Call.playbook_version_id)).first()
    surf = db.scalars(select(Product.id).where(Product.name.startswith("Washing"))).one()
    assert version
    for name, action, payload in (
        ("Order", "create_order", {"items": [{"product_id": str(surf), "quantity": 1}]}),
        ("Two lines", "adjust_stock", {"items": [{"product_id": None}, {"product_id": str(surf)}]}),
        ("Comment", "log_feedback", {"comment": "100% surf, but smells"}),
        ("Odd", "create_order", {"items": "surf"}),
        ("Date", "request_callback", {"callback_on": "2026-12-28"}),
    ):
        shop = save(db, contact(name=name)).id
        call = save(db, new_call(version, contact_id=shop, playbook_spec=SPEC)).id
        ready = new_proposal(
            call, ProposalStatus.READY, action=action, original_payload=payload, payload=payload
        )
        save(db, ready)
    db.commit()
    assert names("proposals", "contact_name", q="SURF") == ["Comment", "Order", "Two lines"]
    assert names("proposals", "contact_name", q="washing") == ["Order", "Two lines"]
    assert names("proposals", "contact_name", q="0% s") == ["Comment"]
    assert names("proposals", "contact_name", q="odd") == ["Odd"]


def test_a_search_finds_what_is_not_on_the_first_page(names: Names) -> None:
    assert names("contacts", "name", limit=1) == ["Verma Mart"]
    assert names("contacts", "name", limit=1, q="asha") == ["Asha Stores"]


@pytest.mark.parametrize("q", ["", " ", "a" * 101, "a\x00b", "a\nb"])
def test_an_odd_search_is_refused(api: TestClient, manager: Headers, q: str) -> None:
    for path in ("contacts", "products", "orders", "proposals"):
        response = api.get(f"/api/v1/{path}", headers=manager, params={"q": q})
        assert response.status_code == 422


def test_lists_are_filtered(names: Names, db: DbSession) -> None:
    owner = save(db, contact(name="Owner", kind=ContactKind.OWNER))
    save(db, Suppression(phone_hash=owner.phone_hash, method="staff"))
    db.commit()
    assert names("contacts", "name", kind="owner") == ["Owner"]
    assert names("contacts", "name", is_suppressed=True) == ["Owner"]
    assert "Owner" not in names("contacts", "name", is_suppressed=False)
    assert names("products", "name", in_stock=True) == []
    assert len(names("products", "name", in_stock=False)) == 2


def test_orders_are_found_by_what_became_of_their_messages(names: Names, db: DbSession) -> None:
    order = db.scalars(select(Order).where(Order.created_at == NOW)).one()
    save(
        db,
        Notification(
            approval_id=order.approval_id,
            recipient_id=db.scalars(select(Contact.id)).first(),
            template="order_confirmed",
            language="hi",
            parameters=[],
            body="Order",
            status=NotificationStatus.FAILED,
            reason="no_consent",
        ),
    )
    db.commit()
    assert names("orders", "contact_name", message_status="failed") == ["Asha Stores"]
    assert names("orders", "contact_name", message_status="unknown") == []


def test_a_proposal_is_summarised_for_the_list(
    api: TestClient, manager: Headers, db: DbSession
) -> None:
    surf = db.scalars(select(Product.id).where(Product.name.startswith("Washing"))).one()
    payload = {"items": [{"product_id": str(surf), "quantity": 10}]}
    call = db.scalars(select(Call)).first()
    assert call
    other = save(
        db, new_call(call.playbook_version_id, contact_id=call.contact_id, playbook_spec=SPEC)
    ).id
    ready = new_proposal(other, ProposalStatus.READY, original_payload=payload, payload=payload)
    proposal = save(db, ready).id
    db.commit()
    [first, *_] = api.get("/api/v1/proposals", headers=manager).json()["items"]
    assert first["summary"] == "Washing powder 1 kg × 10 packet"
    assert api.get(f"/api/v1/proposals/{proposal}", headers=manager).json()["summary"]
    shown = api.get(f"/api/v1/calls/{other}", headers=manager).json()
    assert shown["contact_name"] == "Asha Stores"
    assert [item["id"] for item in shown["proposals"]] == [str(proposal)]


def test_nobody_is_shown_as_unknown(api: TestClient, manager: Headers, db: DbSession) -> None:
    version = db.scalars(select(PlaybookVersion.id)).one()
    tester = save(db, user()).id
    nameless = save(db, contact(name=None, phone_last4="0177")).id
    shown: dict[str, dict[str, Any]] = {
        "Number ending 0177": {"contact_id": nameless},
        "Hidden number": {},
        "Browser test": {"source": CallSource.BROWSER, "tester_id": tester},
        "Deleted person": {"erased_at": NOW},
    }
    for name, changes in shown.items():
        call = save(db, new_call(version, playbook_spec=SPEC, **changes)).id
        proposal = save(db, new_proposal(call, ProposalStatus.READY)).id
        db.commit()
        for path in (f"calls/{call}", f"proposals/{proposal}"):
            response = api.get(f"/api/v1/{path}", headers=manager)
            assert response.json()["contact_name"] == name
    listed = {
        item["contact_name"] for item in api.get("/api/v1/calls", headers=manager).json()["items"]
    }
    assert set(shown) <= listed


def test_calls_are_found_by_contact_and_direction(names: Names) -> None:
    assert names("calls", "contact_name", q="gupta") == ["Gupta General"]
    assert len(names("calls", "contact_name", direction="inbound")) == 4
    assert names("calls", "contact_name", direction="outbound") == []


def test_a_page_of_proposals_reads_the_catalogue_once(
    api: TestClient, manager: Headers, db: DbSession, api_statements: list[str]
) -> None:
    version = db.scalars(select(Call.playbook_version_id)).first()
    assert version
    soap = db.scalars(select(Product.id).where(Product.name.startswith("Soap"))).one()
    asked = []
    for product_id in (soap, soap, new_id()):
        payload = {"items": [{"product_id": str(product_id), "quantity": 2}]}
        call = save(db, new_call(version, playbook_spec=SPEC)).id
        ready = new_proposal(call, ProposalStatus.READY, original_payload=payload, payload=payload)
        asked.append(str(save(db, ready).id))
    db.commit()
    api_statements.clear()
    items = api.get("/api/v1/proposals", headers=manager).json()["items"]
    summaries = {item["id"]: item["summary"] for item in items}
    assert [summaries[item] for item in asked] == [*["Soap 100% pure × 2 packet"] * 2, None]
    assert sum("FROM products" in statement for statement in api_statements) == 1


def test_an_outdated_playbook_does_not_hide_the_others(
    api: TestClient, manager: Headers, db: DbSession
) -> None:
    [shown] = api.get("/api/v1/playbooks", headers=manager).json()
    assert shown["name"] == "Order desk"
    assert shown["spec"] is None
