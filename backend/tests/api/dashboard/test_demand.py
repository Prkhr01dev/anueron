from datetime import timedelta
from typing import Any

import pytest

from app.dashboard import service
from tests.api.dashboard.conftest import DAY, FIRST, LAST, NOON, Count, Get, Shop

PERIOD = {"from": str(FIRST), "to": str(LAST)}


@pytest.fixture(autouse=True)
def today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "_today", lambda: LAST)


def test_no_data_at_all(shop: Shop, get: Get) -> None:
    assert get("analytics/products")["items"] == get("analytics/findings")["items"] == []
    assert get("analytics/people") == {
        "respondents": "Simulated respondents",
        "best": [],
        "quiet": {"count": 0, "items": []},
        "new_callers": 0,
        "previous_new_callers": 0,
        "opt_outs": 0,
        "previous_opt_outs": 0,
    }


def test_products_are_ranked_by_orders_because_units_differ(
    shop: Shop, get: Get, count: Count
) -> None:
    oil = shop.product("Oil", "litre", stock=500)
    shop.order(quantity=100, item=oil, unit="litre")
    shop.order(quantity=2)
    shop.order(quantity=3)
    shop.order(at=NOON - 3 * DAY, quantity=7)
    shown = get("analytics/products")["items"]
    keys = ("name", "unit", "quantity", "orders", "previous_quantity", "available", "days_left")
    assert [tuple(row[key] for key in keys) for row in shown] == [
        ("Soap", "piece", 5, 2, 7, 88, None),
        ("Oil", "litre", 100, 1, 0, 400, None),
    ]
    for row in shown:
        assert count("orders", product=row["id"], **PERIOD) == row["orders"]


def test_one_product_in_two_units_is_never_added_up(shop: Shop, get: Get) -> None:
    for back in range(3):
        shop.order(at=NOON - back * DAY, quantity=10)
    shop.order(quantity=2, unit="box")
    shown = get("analytics/products")["items"]
    assert [(row["unit"], row["quantity"]) for row in shown] == [("piece", 30), ("box", 2)]
    assert {row["stock_unit"] for row in shown} == {"piece"}
    assert shown[0]["days_left"] is not None
    assert shown[1]["days_left"] is None


def test_the_pace_of_stock_ignores_the_filters(shop: Shop, get: Get) -> None:
    _, version = shop.new_playbook("Feedback")
    for back in range(3):
        shop.order(at=NOON - back * DAY, call=shop.call(version=version), quantity=20)
    shop.order(quantity=10)
    [row] = get("analytics/products", playbook=str(shop.playbook))["items"]
    # 70 of 100 went in 3 days, although this playbook only took 10.
    assert (row["quantity"], row["available"], row["days_left"]) == (10, 30, 1)


def names(rows: list[dict[str, Any]]) -> list[str]:
    return [row["name"] for row in rows]


def test_best_customers_by_approved_orders(shop: Shop, get: Get, count: Count) -> None:
    asha, gupta = shop.person("Asha"), shop.person("Gupta")
    shop.order_by(gupta, 0, 3, 4)
    shop.order_by(asha, 0, 1)
    shop.order()  # from nobody we know
    best = get("analytics/people")["best"]
    assert [(row["name"], row["orders"], row["previous_orders"]) for row in best] == [
        ("Asha", 2, 0),
        ("Gupta", 1, 2),
    ]
    assert count("orders", contact=str(asha), **PERIOD) == 2


def test_gone_quiet_is_longer_than_their_own_gap(shop: Shop, get: Get) -> None:
    people = {name: shop.person(name) for name in ("Weekly", "Monthly", "Once", "Back", "SameDay")}
    shop.order_by(people["Weekly"], 11, 18, 25)
    shop.order_by(people["Monthly"], 11, 41)
    shop.order_by(people["Once"], 60)
    shop.order_by(people["Back"], 0, 30, 37)
    shop.order_by(people["SameDay"], 30, 30)
    quiet = get("analytics/people")["quiet"]
    assert (quiet["count"], names(quiet["items"])) == (1, ["Weekly"])
    [weekly] = quiet["items"]
    assert (weekly["orders"], weekly["usual_gap_days"]) == (3, 7)
    assert weekly["last_ordered_on"] == str(LAST - timedelta(days=11))


def test_exactly_the_usual_gap_is_not_quiet_yet(shop: Shop, get: Get) -> None:
    shop.order_by(shop.person("On time"), 7, 14)
    shop.order_by(shop.person("One day late"), 8, 15)
    assert names(get("analytics/people")["quiet"]["items"]) == ["One day late"]


def test_an_order_on_another_playbook_is_no_silence(shop: Shop, get: Get) -> None:
    person = shop.person("Asha")
    shop.order_by(person, 10, 13)
    _, version = shop.new_playbook("Feedback")
    shop.order(call=shop.call(version=version, contact_id=person))
    assert get("analytics/people", playbook=str(shop.playbook))["quiet"]["count"] == 0


def test_only_who_agreed_and_did_not_stop_may_be_called(shop: Shop, get: Get) -> None:
    agreed, silent, stopped = (shop.person(name) for name in ("Agreed", "Never asked", "Stopped"))
    for person in (agreed, silent, stopped):
        shop.order_by(person, 10, 13)
    for person in (agreed, stopped):
        shop.consent(person)
    shop.stop(stopped)
    quiet = get("analytics/people")["quiet"]
    assert {row["name"]: row["may_be_called"] for row in quiet["items"]} == {
        "Agreed": True,
        "Never asked": False,
        "Stopped": False,
    }


def test_new_callers_and_opt_outs_open_their_contacts(shop: Shop, get: Get, count: Count) -> None:
    new, known, before = (shop.person(name) for name in ("New", "Known", "Before"))
    midnight = NOON.replace(hour=0) - 2 * DAY
    shop.call(contact_id=new, started_at=midnight)
    shop.call(contact_id=new)
    shop.call(contact_id=known, started_at=NOON - 40 * DAY)
    shop.call(contact_id=known)
    shop.call(contact_id=before, started_at=midnight - timedelta(seconds=1))
    shop.stop(known, at=NOON)
    shop.stop(before, at=midnight - timedelta(seconds=1))
    people = get("analytics/people")
    assert (people["new_callers"], people["previous_new_callers"]) == (1, 1)
    assert (people["opt_outs"], people["previous_opt_outs"]) == (1, 1)
    days = str(FIRST), str(LAST)
    assert count("contacts", first_call_from=days[0], first_call_to=days[1]) == 1
    assert count("contacts", stopped_from=days[0], stopped_to=days[1]) == 1
