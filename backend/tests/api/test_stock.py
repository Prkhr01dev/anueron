"""Stock that arrives, who waits for it, and what a caller hears about it."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import Engine
from sqlalchemy.orm import Session as DbSession

from app.actions.models import ProposalStatus
from app.commerce.briefing import MOST_PRODUCTS, describe_stock
from app.commerce.models import Product
from app.contacts.models import ConsentPurpose
from tests.api.conftest import VOICE_TOKEN, Audit, Headers
from tests.db.world import (
    build_world,
    consent,
    contact,
    new_call,
    new_proposal,
    product,
    save,
    suppression,
)

PRODUCTS = "/api/v1/products"


@dataclass(frozen=True)
class Shelf:
    shawl: UUID
    waiting: Callable[..., UUID]


@pytest.fixture
def shelf(sync_engine: Engine) -> Shelf:
    with DbSession(sync_engine) as db, db.begin():
        version = build_world(db).published
        shawl = save(db, product(name="Wool shawl", unit="piece")).id

    def waiting(
        name: str | None,
        *,
        agreed: bool = True,
        stopped: bool = False,
        item: UUID = shawl,
        status: ProposalStatus = ProposalStatus.READY,
        quantity: int | None = 20,
    ) -> UUID:
        payload = {"items": [{"product_id": str(item), "quantity": quantity}]}
        with DbSession(sync_engine) as db, db.begin():
            person = save(db, contact(name=name)) if name else None
            if person and agreed:
                save(db, consent(person.id, purpose=ConsentPurpose.AI_CALL))
            if person and stopped:
                save(db, suppression(phone_hash=person.phone_hash))
            call = save(db, new_call(version, contact_id=person.id if person else None))
            changes = {"original_payload": payload, "payload": payload}
            return save(db, new_proposal(call.id, status, **changes)).id

    return Shelf(shawl, waiting)


def test_a_manager_adds_what_arrived_and_a_second_click_adds_nothing(
    api: TestClient, manager: Headers, shelf: Shelf, audit: Audit
) -> None:
    url, arrival = f"{PRODUCTS}/{shelf.shawl}", {"added": 40, "seen_available": 0}
    added = api.post(f"{url}/stock", headers=manager, json=arrival)
    assert (added.status_code, added.json()["available"]) == (200, 40)
    assert api.post(f"{url}/stock", headers=manager, json=arrival).status_code == 409

    [movement] = api.get(f"{url}/movements", headers=manager).json()["items"]
    assert (movement["change"], movement["reason"]) == (40, "adjustment")
    assert movement["proposal_id"] is None
    assert ("product.stock_added", {"added": 40}) in audit()


@pytest.mark.parametrize("added", [0, -5, 1_000_001])
def test_only_an_arrival_can_be_typed_in(
    api: TestClient, manager: Headers, shelf: Shelf, added: int
) -> None:
    arrival = {"added": added, "seen_available": 0}
    url = f"{PRODUCTS}/{shelf.shawl}/stock"
    assert api.post(url, headers=manager, json=arrival).status_code == 422


def test_who_waits_is_whoever_has_an_open_order_for_it(
    api: TestClient, manager: Headers, shelf: Shelf
) -> None:
    asked = [
        shelf.waiting("Asha Stores"),
        shelf.waiting("No Consent Shop", agreed=False),
        shelf.waiting("Stopped Shop", stopped=True),
        shelf.waiting(None, status=ProposalStatus.NEEDS_REVIEW, quantity=None),
    ]
    listed = api.get(f"{PRODUCTS}/{shelf.shawl}/waiting", headers=manager).json()["items"]
    assert [each["proposal_id"] for each in listed] == [str(proposal) for proposal in asked]
    assert [each["can_call"] for each in listed] == [True, False, False, False]
    assert [each["quantity"] for each in listed] == [20, 20, 20, None]
    assert (listed[0]["contact"]["name"], listed[3]["contact"]) == ("Asha Stores", None)


def test_other_products_and_unknown_ones_have_nobody_waiting(
    api: TestClient, manager: Headers, shelf: Shelf, sync_engine: Engine
) -> None:
    with DbSession(sync_engine) as db, db.begin():
        other = save(db, product(name="Cotton towel")).id
    shelf.waiting("Asha Stores")
    assert api.get(f"{PRODUCTS}/{other}/waiting", headers=manager).json()["items"] == []
    assert api.get(f"{PRODUCTS}/{UUID(int=1)}/waiting", headers=manager).status_code == 404


def _stocked(name: str, available: int) -> Product:
    return Product(name=name, unit="piece", available=available)


def test_the_agent_knows_what_is_missing_but_never_how_much_there_is() -> None:
    note = describe_stock([_stocked("Cotton towel", 7341), _stocked("Wool shawl", 0)])
    assert "In stock now: Cotton towel (only by the piece; price not known)\n" in note
    assert "Not in stock now: Wool shawl (only by the piece; price not known)\n" in note
    assert "7341" not in note
    assert "If they ask what you sell or have, name at once three or four things" in note
    assert "Never say how much is left" in note


def test_a_whole_list_is_the_limit_of_what_is_sold() -> None:
    note = describe_stock([_stocked("Cotton towel", 5)])
    assert "The business sells nothing else." in note
    assert "say kindly that we do not keep it" in note
    assert "The business sells more than this list shows." not in note


def test_without_a_list_the_agent_knows_that_it_knows_nothing() -> None:
    """It used to get no word about it, and took whatever a caller asked for."""
    note = describe_stock([])
    assert "you do not know it" in note
    assert "the manager will check whether we have it" in note
    assert "we do not keep it" not in note


def test_the_agent_knows_the_other_names_of_a_product() -> None:
    """Else it would turn away somebody who asks for it by one of them."""
    towel = Product(
        name="Cotton towel", unit="piece", available=5, aliases=["तौलिया", "gamcha", "b", "c"]
    )
    assert (
        "Cotton towel (only by the piece; price not known; also called तौलिया, gamcha, b)\n"
        in describe_stock([towel])
    )


def test_a_long_catalogue_names_what_is_missing_first_and_says_that_it_is_not_all() -> None:
    many = [_stocked(f"Towel {number}", 5) for number in range(MOST_PRODUCTS)]
    note = describe_stock([*many, _stocked("Wool shawl", 0)])
    assert "Not in stock now: Wool shawl (only by the piece; price not known)\n" in note
    assert "The business sells more than this list shows." in note
    # It gave that promise for things it knew nothing about.
    assert "we will call them when it is back" not in " ".join(note.split())
    assert "The business sells nothing else." not in note
    assert f"Towel {MOST_PRODUCTS - 1} " not in note


def test_an_owner_sets_changes_and_removes_a_price(
    api: TestClient, owner: Headers, shelf: Shelf, audit: Audit
) -> None:
    url = f"{PRODUCTS}/{shelf.shawl}/price"

    def put(price: str | None, seen: int | None) -> tuple[int, int | None]:
        body = {"price": price, "seen_price_paise": seen}
        response = api.put(url, headers=owner, json=body)
        return response.status_code, response.json().get("price_paise")

    assert api.get(PRODUCTS, headers=owner).json()["items"][0]["price_paise"] is None
    assert put("₹450", None) == (200, 45_000)
    assert put("1,250.50", 45_000) == (200, 125_050)
    # Somebody else still looks at the old price. Theirs must not win unseen.
    assert put("400", 45_000) == (409, None)
    assert put("400", None) == (409, None)
    assert api.get(PRODUCTS, headers=owner).json()["items"][0]["price_paise"] == 125_050
    assert put(None, 125_050) == (200, None)
    # The same price again is no change.
    assert put(None, None) == (200, None)
    changes = [detail for action, detail in audit() if action == "product.price_set"]
    assert changes == [
        {"from_paise": None, "to_paise": 45_000},
        {"from_paise": 45_000, "to_paise": 125_050},
        {"from_paise": 125_050, "to_paise": None},
    ]


@pytest.mark.parametrize("price", ["0", "-5", "cheap", "450.505", 450.5, True])
def test_a_price_must_be_a_real_amount(
    api: TestClient, owner: Headers, shelf: Shelf, price: object
) -> None:
    body = {"price": price, "seen_price_paise": None}
    status = api.put(f"{PRODUCTS}/{shelf.shawl}/price", headers=owner, json=body).status_code
    assert status == (200 if price == 450.5 else 422)


def test_only_an_owner_sets_a_price(api: TestClient, manager: Headers, shelf: Shelf) -> None:
    body = {"price": "450", "seen_price_paise": None}
    url = f"{PRODUCTS}/{shelf.shawl}/price"
    assert api.put(url, headers=manager, json=body).status_code == 403
    assert api.put(url, json=body).status_code == 401


def test_two_people_cannot_set_a_price_at_once(
    api: TestClient, owner: Headers, shelf: Shelf
) -> None:
    def put(price: str) -> int:
        body = {"price": price, "seen_price_paise": None}
        response: Response = api.put(f"{PRODUCTS}/{shelf.shawl}/price", headers=owner, json=body)
        return response.status_code

    with ThreadPoolExecutor() as pool:
        assert sorted(pool.map(put, ["450", "460"])) == [200, 409]


def test_an_import_takes_a_price_or_none(api: TestClient, owner: Headers) -> None:
    rows = [
        'Clay cup,,piece,3,"1,250"',
        "Clay pot,,piece,3,₹45.50",
        "Clay bowl,,piece,3,",
        "Clay jug,,piece,3,0",
        "Clay vase,,piece,3,-20",
        "Clay tile,,piece,3,ask me",
    ]
    sheet = "\n".join(["name,aliases,unit,stock,price", *rows])
    headers = owner | {"Content-Type": "text/csv"}
    report = api.post(f"{PRODUCTS}/import", headers=headers, content=sheet.encode()).json()
    assert report["valid_rows"] == 3
    assert [each["row"] for each in report["errors"]] == [5, 6, 7]
    assert all(each["reason"].startswith("price: ") for each in report["errors"])
    saved = api.get(PRODUCTS, headers=owner).json()["items"]
    prices = {each["name"]: each["price_paise"] for each in saved}
    assert prices == {"Clay cup": 125_000, "Clay pot": 4_550, "Clay bowl": None}


def test_the_agent_gets_each_price_beside_its_unit() -> None:
    priced = Product(name="Clay cup", unit="piece", available=3, price_paise=4_550)
    note = describe_stock([priced, _stocked("Clay pot", 3)])
    assert "Clay cup (only by the piece; ₹45.50 for one piece)" in note
    assert "Clay pot (only by the piece; price not known)" in note
    assert "Never guess one" in note


def test_the_lookup_tells_a_price_only_if_there_is_one(
    api: TestClient, sync_engine: Engine
) -> None:
    with DbSession(sync_engine) as db, db.begin():
        save(db, product(name="Clay cup", price_paise=4_550))
        save(db, product(name="Clay pot"))
    headers = {"Authorization": f"Bearer {VOICE_TOKEN}"}
    asked = {"names": ["clay cups", "clay pot"]}
    found = api.post("/api/v1/voice/products/lookup", headers=headers, json=asked).json()
    assert [each["matches"][0]["price"] for each in found] == ["₹45.50", None]
