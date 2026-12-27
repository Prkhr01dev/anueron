from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.actions.models import ProposalStatus
from app.calls.models import CallState
from app.dashboard import service
from app.evidence.models import ValueStatus
from app.jobs.models import Job, JobStatus
from app.notifications.models import NotificationStatus
from tests.api.conftest import Headers
from tests.api.dashboard.conftest import DAY, LAST, NOON, Count, Get, Json, Shop
from tests.db.world import new_value, save

NOTHING: Json = {
    "requests": {"count": 0, "oldest_at": None},
    "value_calls": 0,
    "unread_calls": 0,
    "unknown_calls": 0,
    "message_problems": 0,
    "empty_products": 0,
    "late_orders": 0,
    "orders_due_today": 0,
    "running_out": [],
}


@pytest.fixture(autouse=True)
def today(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(service, "_today", lambda: LAST)


def test_nothing_needs_anybody(shop: Shop, get: Get) -> None:
    shop.call()
    shop.message(shop.order(), NotificationStatus.PREVIEW)
    assert get("analytics/attention") == NOTHING


def test_it_is_about_now_and_not_about_the_period(shop: Shop, get: Get, count: Count) -> None:
    long_ago = NOON - 200 * DAY
    oldest = datetime(2026, 6, 1, tzinfo=UTC)
    shop.request(ProposalStatus.READY, shop.call(started_at=long_ago), created_at=oldest)
    shop.request(ProposalStatus.NEEDS_REVIEW)
    shop.call(CallState.DIAL_UNKNOWN, started_at=long_ago)
    shop.product("Oil", "litre", stock=0)
    shown = get("analytics/attention")
    assert shown["requests"]["count"] == count("proposals", is_open=True) == 2
    assert datetime.fromisoformat(shown["requests"]["oldest_at"]) == oldest
    assert shown["unknown_calls"] == count("calls", state="dial_unknown") == 1
    assert shown["empty_products"] == count("products", in_stock=False) == 1


def test_a_value_waits_only_when_no_request_is_built_on_it(
    shop: Shop, get: Get, api: TestClient, manager: Headers
) -> None:
    spec = {
        "name": "Any",
        "actions": [{"use": "create_order", "from": "items", "approve": "owner"}],
    }
    with_request = shop.call(playbook_spec=spec)
    shop.request(ProposalStatus.NEEDS_REVIEW, with_request)
    save(shop.db, new_value(with_request, field_key="items", status=ValueStatus.NEEDS_REVIEW))
    alone = shop.call(playbook_spec=spec)
    for key in ("items", "needed_by"):
        save(shop.db, new_value(alone, field_key=key, status=ValueStatus.NEEDS_REVIEW))
    # A request on the same field of another call says nothing about this one.
    only_items = shop.call(playbook_spec=spec)
    save(shop.db, new_value(only_items, field_key="items", status=ValueStatus.NEEDS_REVIEW))
    assert get("analytics/attention")["value_calls"] == 2
    summary = api.get("/api/v1/summary", params={"date": "2026-12-20"}, headers=manager).json()
    assert {value["call_id"] for value in summary["waiting"]["values"]} == {
        str(alone),
        str(only_items),
    }


def test_calls_that_could_not_be_read(shop: Shop, get: Get, count: Count) -> None:
    call = shop.call()
    for kind, status in (("extract", JobStatus.FAILED), ("transcribe", JobStatus.FAILED)):
        save(shop.db, Job(kind=kind, subject_id=call, status=status, error="bad"))
    save(shop.db, Job(kind="extract", subject_id=shop.call()))
    assert get("analytics/attention")["unread_calls"] == 1 == count("calls", needs="reading")


def test_a_request_with_two_failed_messages_counts_once(shop: Shop, get: Get, count: Count) -> None:
    order = shop.order()
    shop.message(order, NotificationStatus.FAILED)
    shop.message(order, NotificationStatus.UNKNOWN, "other")
    # A message about a change of stock belongs to no order, and must not be forgotten.
    shop.message(shop.approve(action="adjust_stock"), NotificationStatus.FAILED)
    problems = get("analytics/attention")["message_problems"]
    assert problems == count("proposals", has_message_problem=True) == 2


def test_running_out_needs_three_days_of_orders(shop: Shop, get: Get) -> None:
    oil = shop.product("Oil", "litre", stock=16)
    for back in (0, 0, 1):
        shop.order(at=NOON - back * DAY, item=oil, quantity=2, unit="litre")
    assert get("analytics/attention")["running_out"] == []
    shop.order(at=NOON - 2 * DAY, item=oil, quantity=2, unit="litre")
    # 8 of 16 litres went in 3 days, so the other 8 last another 3.
    [shown] = get("analytics/attention")["running_out"]
    assert (shown["name"], shown["available"], shown["days_left"]) == ("Oil", 8, 3)
    # Seven days is still soon. One order more leaves none, and then it is not running out.
    shop.order(item=oil, quantity=8, unit="litre")
    shown_now = get("analytics/attention")
    assert (shown_now["running_out"], shown_now["empty_products"]) == ([], 1)


def test_the_pace_starts_with_the_first_order_ever(shop: Shop, get: Get) -> None:
    oil = shop.product("Oil", "litre", stock=60)
    for back in range(3):
        shop.order(at=NOON - back * DAY, item=oil, quantity=10, unit="litre")
    # 30 in 3 days, not 30 in 7 days.
    assert get("analytics/attention")["running_out"][0]["days_left"] == 3


def test_the_pace_is_of_the_last_seven_days_whatever_is_shown(
    shop: Shop, get: Get, api: TestClient, manager: Headers
) -> None:
    oil = shop.product("Oil", "litre", stock=1000)
    # 700 long ago, and 70 in the last seven days: 230 are left for 23 days, not for one or two.
    for back, quantity in ((7, 700), (6, 10), (3, 30), (0, 30)):
        shop.order(at=NOON - back * DAY, item=oil, quantity=quantity, unit="litre")
    assert get("analytics/attention")["running_out"] == []
    shop.order(item=oil, quantity=140, unit="litre")
    shown = get("analytics/attention")
    # 210 in 7 days leave 90 for 3 days.
    assert [row["days_left"] for row in shown["running_out"]] == [3]
    for days in ({}, {"from": "2026-12-20", "to": "2026-12-20"}, {"from": "2026-10-01"}):
        reply = api.get("/api/v1/analytics/attention", params=days, headers=manager)
        assert reply.json() == shown
