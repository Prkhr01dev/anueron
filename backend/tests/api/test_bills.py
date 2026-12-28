"""How an order left, and the bill for it."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select, update
from sqlalchemy.orm import Session as DbSession

from app.actions.models import Decision, ProposalStatus
from app.commerce.bills import _financial_year
from app.commerce.models import Bill, Order, OrderLine
from app.commerce.schemas import MAX_QUANTITY
from app.core import quotas
from app.core.schemas import IST
from app.identity.models import Business
from tests.api.conftest import Audit, Headers
from tests.db.world import (
    build_world,
    contact,
    new_approval,
    new_call,
    new_proposal,
    product,
    save,
)

Json = dict[str, Any]
BY_VEHICLE = {
    "way": "vehicle",
    "vehicle": "Tata Ace",
    "vehicle_number": "up32 ab 1234",
    "driver": "रमेश",
    "supervisor": "Meera",
}
SELLER = {
    "seller_address": "12 Station Road, Lucknow",
    "seller_phone": "+91 90000 00001",
    "seller_gstin": "09aaaaa0000a1z5",
}
Send = Callable[..., Any]


@pytest.fixture
def sold(sync_engine: Engine) -> tuple[str, list[str]]:
    """An approved order of 4 and 3 pieces, for made-up shop Asha Stores."""
    with DbSession(sync_engine) as db, db.begin():
        world = build_world(db)
        person = save(db, contact(name="Asha Stores")).id
        call = save(db, new_call(world.published, contact_id=person)).id
        proposal = save(db, new_proposal(call, ProposalStatus.APPROVED)).id
        payload = {"items": [], "address": "Gali 4, Kanpur"}
        approval = new_approval(proposal, Decision.APPROVED, world.owner, final_payload=payload)
        order = save(db, Order(approval_id=save(db, approval).id)).id
        products = [save(db, product(name=name)).id for name in ("Bar", "Powder")]
        for item, quantity in zip(products, (4, 3), strict=True):
            save(db, OrderLine(order_id=order, product_id=item, quantity=quantity, unit="piece"))
    return str(order), [str(item) for item in products]


@pytest.fixture
def hand_over(api: TestClient, manager: Headers, sold: tuple[str, list[str]]) -> Send:
    def send(seen: int = 0, how: Json | None = BY_VEHICLE) -> Any:  # noqa: ANN401
        body = {"stage": "handed_over", "seen_steps": seen, "dispatch": how}
        return api.post(f"/api/v1/orders/{sold[0]}/steps", headers=manager, json=body)

    return send


@pytest.fixture
def bill(api: TestClient, manager: Headers, sold: tuple[str, list[str]]) -> Send:
    def send(seen: int = 0, **changes: object) -> Any:  # noqa: ANN401
        prices = [
            {"product_id": item, "price": price}
            for item, price in zip(sold[1], ("45.50", "1,200"), strict=True)
        ]
        body = {"prices": prices, "delivery": "50", "discount": "0", "seen_bills": seen}
        return api.post(f"/api/v1/orders/{sold[0]}/bills", headers=manager, json=body | changes)

    return send


def test_an_order_is_handed_over_with_how_it_left(hand_over: Send, audit: Audit) -> None:
    order = hand_over().json()
    assert order["stage"] == "handed_over"
    assert order["dispatch"] | BY_VEHICLE | {"vehicle_number": "UP32 AB 1234"} == order["dispatch"]
    assert (order["dispatch"]["set_by"], order["dispatches"]) == ("manager@example.test", 1)
    # No name of a driver in the audit log.
    assert ("order.dispatch_set", {"way": "vehicle"}) in audit()


def test_nothing_is_handed_over_without_saying_how(
    api: TestClient, owner: Headers, sold: tuple[str, list[str]], hand_over: Send
) -> None:
    assert hand_over(how=None).status_code == 422
    order = api.get(f"/api/v1/orders/{sold[0]}", headers=owner).json()
    assert (order["stage"], order["dispatch"], order["steps"]) == ("to_prepare", None, [])


@pytest.mark.parametrize(
    "change",
    [
        {"driver": None},
        {"vehicle_number": " "},
        {"supervisor": None},
        {"way": "collected"},
        {"driver": "Ramesh 90000 00001"},
        {"driver": "x" * 81},
    ],
)
def test_half_or_odd_details_are_refused(hand_over: Send, change: Json) -> None:
    assert hand_over(how=BY_VEHICLE | change).status_code == 422


def test_only_handing_over_takes_the_details(
    api: TestClient, manager: Headers, sold: tuple[str, list[str]]
) -> None:
    body = {"stage": "ready", "seen_steps": 0, "dispatch": BY_VEHICLE}
    path = f"/api/v1/orders/{sold[0]}/steps"
    assert api.post(path, headers=manager, json=body).status_code == 422


def test_the_same_click_twice_saves_once_and_a_colleagues_other_words_stop_it(
    hand_over: Send,
) -> None:
    hand_over()
    assert hand_over().json()["dispatches"] == 1
    assert hand_over(how=BY_VEHICLE | {"driver": "Suresh"}).status_code == 409


def test_details_are_corrected_and_go_with_the_step_back(
    api: TestClient, manager: Headers, sold: tuple[str, list[str]], hand_over: Send, bill: Send
) -> None:
    path = f"/api/v1/orders/{sold[0]}"
    changed = BY_VEHICLE | {"driver": "Suresh", "seen_dispatches": 1}
    assert api.put(f"{path}/dispatch", headers=manager, json=changed).status_code == 409
    hand_over()
    order = api.put(f"{path}/dispatch", headers=manager, json=changed).json()
    assert (order["dispatch"]["driver"], order["dispatches"]) == ("Suresh", 2)
    assert api.put(f"{path}/dispatch", headers=manager, json=changed).status_code == 409

    made = bill().json()
    assert made["dispatch"]["driver"] == "Suresh"
    back = {"stage": "ready", "seen_steps": 1}
    api.post(f"{path}/steps", headers=manager, json=back)
    assert api.get(f"/api/v1/bills/{made['id']}", headers=manager).json()["dispatch"] is None


def test_earlier_words_are_offered_once_each(
    api: TestClient, manager: Headers, hand_over: Send
) -> None:
    hand_over()
    offered = api.get("/api/v1/orders/dispatch-suggestions", headers=manager).json()
    # The world's own order left with the same vehicle and supervisor.
    vehicle = {"vehicle": "Tata Ace", "vehicle_number": "UP32 AB 1234"}
    assert offered == {
        "vehicles": [vehicle],
        "drivers": ["रमेश", "Ramesh"],
        "supervisors": ["Meera"],
    }


def test_a_bill_adds_up(bill: Send, sold: tuple[str, list[str]], audit: Audit) -> None:
    made = bill(discount="82", note="Pay by Friday", **SELLER).json()
    assert [(line["product_name"], line["amount_paise"]) for line in made["lines"]] == [
        ("Bar", 18_200),
        ("Powder", 360_000),
    ]
    assert (made["goods_paise"], made["discount_paise"], made["delivery_paise"]) == (
        378_200,
        8_200,
        5_000,
    )
    assert made["total_paise"] == 375_000
    assert (made["customer"], made["address"]) == ("Asha Stores", "Gali 4, Kanpur")
    assert made | SELLER | {"seller_gstin": "09AAAAA0000A1Z5", "note": "Pay by Friday"} == made
    assert (made["order_id"], made["is_replaced"], made["dispatch"]) == (sold[0], False, None)
    assert ("bill.made", {"order_id": sold[0]}) in audit()


def test_a_corrected_bill_gets_the_next_number_and_the_first_stays(
    api: TestClient, manager: Headers, sold: tuple[str, list[str]], bill: Send
) -> None:
    first, second = bill().json(), bill(1, delivery="0").json()
    year = _financial_year(datetime.now(IST))
    assert [made["number"] for made in (first, second)] == [
        f"{year}-{(year + 1) % 100:02}/{number:04}" for number in (1, 2)
    ]
    again = api.get(f"/api/v1/bills/{first['id']}", headers=manager).json()
    assert again == first | {"is_replaced": True}
    order = api.get(f"/api/v1/orders/{sold[0]}", headers=manager).json()
    assert [(each["id"], each["total_paise"]) for each in order["bills"]] == [
        (made["id"], made["total_paise"]) for made in (first, second)
    ]


def test_a_second_click_makes_no_second_bill(bill: Send, sync_engine: Engine) -> None:
    with ThreadPoolExecutor(2) as pool:
        made = list(pool.map(lambda _: bill(), range(2)))
    assert sorted(each.status_code for each in made) == [200, 409]
    with DbSession(sync_engine) as db:
        # One of them is the world's own.
        assert db.scalar(select(func.count()).select_from(Bill)) == 2


@pytest.mark.parametrize(
    "change",
    [
        {"discount": "3783"},
        {"discount": "-1"},
        {"delivery": "1.234"},
        {"prices": []},
        {"seller_gstin": "12345"},
        {"seller_phone": "call me"},
        {"note": "x" * 201},
        {"note": "Ask 90000 00001"},
    ],
)
def test_an_odd_bill_is_refused(bill: Send, change: Json) -> None:
    assert bill(**change).status_code == 422


def test_each_product_needs_exactly_one_price(bill: Send, sold: tuple[str, list[str]]) -> None:
    one, two = ({"product_id": item, "price": "10"} for item in sold[1])
    unknown = {"product_id": str(UUID(int=1)), "price": "10"}
    for prices in ([one], [one, one], [one, two, unknown], [one, one, two]):
        assert bill(prices=prices).status_code == 422


def test_the_goods_may_be_free_after_a_discount(bill: Send) -> None:
    assert bill(discount="3782", delivery="0").json()["total_paise"] == 0


def test_the_largest_bill_still_adds_up(
    bill: Send, sold: tuple[str, list[str]], sync_engine: Engine
) -> None:
    with DbSession(sync_engine) as db, db.begin():
        item = save(db, product(name="Lorry")).id
        line = OrderLine(order_id=UUID(sold[0]), product_id=item, quantity=MAX_QUANTITY, unit="x")
        save(db, line)
    prices = [{"product_id": each, "price": "1000000"} for each in (*sold[1], str(item))]
    made = bill(prices=prices).json()
    assert made["total_paise"] == (MAX_QUANTITY + 7) * 100_000_000 + 5_000


def test_the_next_bill_starts_with_the_last_sellers_details(
    api: TestClient, manager: Headers, bill: Send
) -> None:
    def last() -> Json:
        details: Json = api.get("/api/v1/bills/last-seller", headers=manager).json()
        return details

    assert last() == dict.fromkeys(SELLER)
    bill(**SELLER)
    assert last() == SELLER | {"seller_gstin": "09AAAAA0000A1Z5"}


def test_renaming_the_business_leaves_a_bill_as_it_was(
    api: TestClient, manager: Headers, bill: Send, sync_engine: Engine
) -> None:
    made = bill().json()
    with DbSession(sync_engine) as db, db.begin():
        db.execute(update(Business).values(name="Another name"))
    assert api.get(f"/api/v1/bills/{made['id']}", headers=manager).json() == made


def test_bills_have_a_limit(bill: Send, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(quotas.MAX_ROWS, "bills", 1)
    assert bill().status_code == 409


@pytest.mark.parametrize(
    ("day", "year"), [("2026-12-28", 2026), ("2027-03-31", 2026), ("2027-04-01", 2027)]
)
def test_a_financial_year_starts_in_april(day: str, year: int) -> None:
    assert _financial_year(datetime.fromisoformat(day)) == year
