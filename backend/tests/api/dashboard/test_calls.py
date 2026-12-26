from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.actions.models import ProposalStatus
from app.calls.models import CallSource, CallState, Direction
from app.commerce.models import Order
from tests.api.conftest import Headers
from tests.api.dashboard.conftest import DAY, FIRST, LAST, NOON, Count, Get, Json, Shop
from tests.db.world import save

OUTCOMES = ("completed", "ended_early", "not_reached", "processing")
PERIOD = {"from": str(FIRST), "to": str(LAST)}


def total(figures: Json, *keys: str) -> int:
    return sum(day[key] for day in figures["days"] for key in keys or OUTCOMES)


def test_nothing_at_all_is_zero_and_says_so(shop: Shop, get: Get) -> None:
    shown = get()
    assert shown["headline"] == "There were no calls."
    assert total(shown) == 0
    assert set(shown["path"].values()) == {0}
    assert shown["incoming"] == {"calls": 0, "hours": [], "busiest": []}
    assert shown["talk"] == {"calls": 0, "minutes": 0, "median_seconds": None}
    assert shown["previous"]["days"] == [0, 0, 0]


def test_every_day_is_there_and_the_counts_add_up(shop: Shop, get: Get) -> None:
    for number, state in enumerate(CallState, start=1):
        for _ in range(number):
            shop.call(state)
    shop.call(started_at=NOON - DAY)
    shown = get()
    assert shown["respondents"] == "Simulated respondents"
    assert [day["date"] for day in shown["days"]] == ["2026-12-18", "2026-12-19", "2026-12-20"]
    # queued and cancelled calls were never attempted, so 1 + 2 are left out
    assert total(shown) == sum(range(3, 10)) + 1 == shown["path"]["calls"]
    assert total(shown, "completed") == shown["path"]["completed"]


def test_each_day_agrees_with_its_daily_summary(
    shop: Shop, get: Get, api: TestClient, manager: Headers
) -> None:
    for number, state in enumerate(CallState, start=1):
        for back in range(number):
            shop.call(state, started_at=NOON - back % 3 * DAY)
    shop.request(ProposalStatus.READY)
    shop.request(ProposalStatus.NEEDS_REVIEW, shop.call(started_at=NOON - DAY))
    shown = get()
    waiting = 0
    for day in shown["days"]:
        on = {"date": day["date"]}
        summary = api.get("/api/v1/summary", params=on, headers=manager).json()
        assert {key: summary["calls"][key] for key in OUTCOMES} == {
            key: day[key] for key in OUTCOMES
        }
        waiting += len(summary["waiting"]["proposals"])
    assert shown["waiting"] == waiting == 2


@pytest.fixture
def filters(shop: Shop) -> list[Json]:
    """Two playbooks with calls, orders and requests, and each way to filter them."""
    feedback, version = shop.new_playbook("Feedback")
    for state in (CallState.COMPLETED, CallState.NOT_REACHED):
        shop.call(
            state,
            version=version,
            direction=Direction.OUTBOUND,
            source=CallSource.BROWSER,
            tester_id=shop.owner,
        )
    shop.order(quantity=5)
    shop.order(at=NOON - DAY)
    shop.order(at=NOON - 3 * DAY)
    shop.approve(action="log_feedback")
    shop.request(ProposalStatus.READY)
    shop.request(ProposalStatus.DECLINED)
    # Never counted: a request of a call that ended early is not on the path.
    shop.request(ProposalStatus.READY, shop.call(CallState.ENDED_EARLY))
    return [
        {},
        {"playbook": str(feedback)},
        {"playbook": str(shop.playbook)},
        {"direction": "inbound"},
    ]


def test_every_count_opens_its_records(get: Get, count: Count, filters: list[Json]) -> None:
    for chosen in filters:
        shown, about = get(**chosen), PERIOD | chosen
        for day in shown["days"]:
            on = about | {"from": day["date"], "to": day["date"]}
            for outcome in OUTCOMES:
                assert count("calls", outcome=outcome, **on) == day[outcome]
        path = shown["path"]
        assert count("calls", outcome="attempted", **about) == path["calls"]
        assert count("calls", step="completed", **about) == path["completed"]
        assert count("calls", step="request", **about) == path["with_request"]
        assert count("calls", step="approved", **about) == path["with_approved_request"]
        assert count("calls", step="order", **about) == path["with_order"]
        assert count("orders", **about) == shown["orders"]
        assert count("proposals", is_open=True, **about) == shown["waiting"]


def test_the_path_of_a_call_only_shrinks(get: Get, filters: list[Json]) -> None:
    path = get(**filters[0])["path"]
    assert path == {
        "calls": 9,
        "completed": 7,
        "with_request": 6,
        "with_approved_request": 4,
        "with_order": 3,
        "waiting": 1,
    }
    assert get(**filters[0])["headline"] == (
        "9 calls, 7 completed. 2 orders approved. "
        "2 requests from these calls still wait for a decision."
    )


def test_the_headline_and_every_figure_follow_the_chosen_days(shop: Shop, get: Get) -> None:
    for back in (0, 1, 1, 4):
        shop.call(started_at=NOON - back * DAY)
    shop.order(at=NOON - DAY, call=shop.call(started_at=NOON - 9 * DAY))
    days = {"from": "2026-12-19", "to": "2026-12-19"}
    assert get(**days)["headline"] == "2 calls, 2 completed. 1 order approved."
    assert get()["headline"] == "3 calls, 3 completed. 1 order approved."
    month = get(**{"from": "2026-12-01"})
    assert month["headline"] == "5 calls, 5 completed. 1 order approved."
    assert sum(get(**{"from": "2026-12-19"})["previous"]["days"]) == 0
    assert sum(get()["previous"]["days"]) == get()["previous"]["path"]["calls"] == 1


def test_two_requests_of_one_call_are_one_call(shop: Shop, get: Get) -> None:
    call = shop.call()
    shop.order(call=call)
    shop.approve(call, action="log_feedback")
    shop.request(ProposalStatus.READY, call, action="adjust_stock")
    path = get()["path"]
    assert path["with_request"] == path["with_approved_request"] == path["with_order"] == 1
    assert path["waiting"] == 0


def test_a_day_runs_from_midnight_to_midnight_in_india(shop: Shop, get: Get) -> None:
    midnight = datetime(2026, 12, 19, 18, 30, tzinfo=UTC)
    second = timedelta(seconds=1)
    for at in (midnight - second, midnight, midnight + DAY - second, midnight + DAY):
        shop.call(started_at=at)
        save(shop.db, Order(approval_id=shop.approve(shop.call(started_at=None)), created_at=at))
    shown = get()
    assert [day["completed"] for day in shown["days"]] == [0, 1, 2]
    assert shown["orders"] == 3


def test_the_period_before_has_the_same_length_and_filters(shop: Shop, get: Get) -> None:
    shop.call()
    for state in (CallState.COMPLETED, CallState.NOT_REACHED):
        shop.call(state, started_at=NOON - 3 * DAY)
    shop.call(started_at=NOON - 6 * DAY)
    shop.order(at=NOON - 5 * DAY, call=shop.call(started_at=NOON - 9 * DAY))
    previous = get()["previous"]
    assert previous["days"] == [0, 0, 2]
    assert (previous["path"]["calls"], previous["path"]["completed"]) == (2, 1)
    assert previous["orders"] == 1
    other, _ = shop.new_playbook("Feedback")
    assert get(playbook=str(other))["previous"]["orders"] == 0


def test_hours_are_shown_from_twenty_incoming_calls(shop: Shop, get: Get, count: Count) -> None:
    # Sunday 20 December, 23:59 in India: still Sunday, although later than noon in London.
    late = datetime(2026, 12, 20, 23, 59, tzinfo=NOON.tzinfo)
    for _ in range(12):
        shop.call(started_at=late)
    for _ in range(7):
        shop.call(started_at=late - timedelta(hours=23, minutes=59))
    shop.call(direction=Direction.OUTBOUND, source=CallSource.BROWSER, tester_id=shop.owner)
    few = get()["incoming"]
    assert few == {"calls": 19, "hours": [], "busiest": []}
    shop.call(started_at=late - timedelta(hours=23, minutes=59, seconds=1))
    incoming = get()["incoming"]
    assert incoming["hours"] == [
        {"weekday": 6, "hour": 23, "calls": 1},
        {"weekday": 7, "hour": 0, "calls": 7},
        {"weekday": 7, "hour": 23, "calls": 12},
    ]
    assert incoming["busiest"] == [{"weekday": 7, "hour": 23, "calls": 12}]
    for cell in incoming["hours"]:
        at = {"weekday": cell["weekday"], "hour": cell["hour"]}
        assert count("calls", direction="inbound", **PERIOD, **at) == cell["calls"]
    for _ in range(5):
        shop.call(started_at=late - timedelta(hours=23, minutes=59))
    assert len(get()["incoming"]["busiest"]) == 2


def test_length_of_calls_is_measured_on_recordings(shop: Shop, get: Get, count: Count) -> None:
    for seconds in (60, 60, 90, 600):
        shop.call(recording_ms=seconds * 1000)
    shop.call(CallState.NOT_REACHED)
    assert get()["talk"] == {"calls": 4, "minutes": 14, "median_seconds": None}
    shop.call(recording_ms=30_000)
    assert get()["talk"] == {"calls": 5, "minutes": 14, "median_seconds": 60}
    assert count("calls", is_recorded=True, **PERIOD) == 5


@pytest.mark.parametrize("section", ["", "/products", "/findings", "/people", "/quality"])
@pytest.mark.parametrize(
    ("query", "status"),
    [
        ({"from": "2026-10-01", "to": "2026-12-31"}, 200),
        ({"from": "2026-09-30", "to": "2026-12-31"}, 422),
        ({"from": "2026-12-20", "to": "2026-12-19"}, 422),
        ({"from": "2000-01-01", "to": "2000-01-01"}, 200),
        ({"from": "0001-01-01", "to": "0001-01-02"}, 422),
        ({"from": "2026-12-20"}, 422),
        ({"from": "2026-12-20", "to": "2026-12-20", "playbook": str(uuid4())}, 404),
        ({"from": "2026-12-20", "to": "2026-12-20", "direction": "up"}, 422),
    ],
)
def test_periods_are_checked(
    api: TestClient, manager: Headers, section: str, query: dict[str, str], status: int
) -> None:
    response = api.get(f"/api/v1/analytics{section}", params=query, headers=manager)
    assert response.status_code == status, response.text
