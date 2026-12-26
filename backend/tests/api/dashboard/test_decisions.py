"""Decisions, orders and requests mean the same in Approvals, in Orders and on the dashboard."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.actions.models import Approval, Decision, ProposalStatus
from app.core.schemas import IST
from tests.api.conftest import Headers
from tests.api.dashboard.conftest import DAY, FIRST, LAST, NOON, Count, Get, Json, Shop
from tests.db.world import new_approval, save

DECIDED = {"decided_from": str(FIRST), "decided_to": str(LAST)}


def decide(shop: Shop, decision: Decision, at: datetime, called: datetime = NOON) -> UUID:
    call = shop.call(started_at=called)
    request = shop.request(ProposalStatus(decision), call, action="log_feedback")
    row: Approval = new_approval(request, decision, shop.owner, created_at=at)
    return save(shop.db, row).id


def test_the_views_count_what_their_lists_show(
    shop: Shop, get: Get, count: Count, api: TestClient, manager: Headers
) -> None:
    today = datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    first = today - 6 * DAY
    for status in (ProposalStatus.READY, ProposalStatus.READY, ProposalStatus.NEEDS_REVIEW):
        shop.request(status)
    decide(shop, Decision.APPROVED, first)
    decide(shop, Decision.DECLINED, today)
    decide(shop, Decision.APPROVED, first - timedelta(seconds=1))
    shop.db.commit()
    counts = api.get("/api/v1/proposals/open", headers=manager).json()
    since = counts["decided_from"]
    assert since == str(first.date())
    assert counts["count"] == get("analytics/attention")["requests"]["count"] == 3
    assert counts["count"] == count("proposals", is_open=True)
    assert counts["ready"] == count("proposals", status="ready") == 2
    assert counts["needs_review"] == count("proposals", status="needs_review") == 1
    assert counts["decided"] == count("proposals", decided_from=since) == 2
    week = {"from": since, "to": str(today.date())}
    assert counts["decided"] == get("analytics/quality", **week)["now"]["decided"]


def test_a_decision_counts_on_its_own_day_as_an_order_does(
    shop: Shop, get: Get, count: Count
) -> None:
    long_ago = NOON - 60 * DAY
    decide(shop, Decision.APPROVED, NOON, called=long_ago)
    decide(shop, Decision.DECLINED, NOON - DAY, called=long_ago)
    decide(shop, Decision.APPROVED, NOON + 5 * DAY)
    decide(shop, Decision.APPROVED, NOON - 3 * DAY)
    quality = get("analytics/quality")
    now = quality["now"]
    assert (now["decided"], now["approved"], quality["previous"]["decided"]) == (2, 1, 1)
    assert now["decided"] == count("proposals", **DECIDED)
    assert now["approved"] == count("proposals", status="approved", **DECIDED)
    assert count("proposals", decided_to=str(LAST)) == 3


def test_a_decision_belongs_to_a_day_in_india(shop: Shop, count: Count) -> None:
    midnight = datetime(2026, 12, 19, 18, 30, tzinfo=UTC)
    decide(shop, Decision.APPROVED, midnight - timedelta(seconds=1))
    decide(shop, Decision.APPROVED, midnight)
    assert count("proposals", decided_from="2026-12-20") == 1
    assert count("proposals", decided_from="2026-12-19", decided_to="2026-12-19") == 1


def test_day_headings_count_the_whole_list(
    shop: Shop, api: TestClient, manager: Headers, count: Count
) -> None:
    midnight = datetime(2026, 12, 19, 18, 30, tzinfo=UTC)
    asha = shop.person("Asha")
    for number, at in enumerate((midnight - timedelta(seconds=1), midnight, NOON, NOON)):
        call = shop.call(contact_id=asha if number else None)
        shop.request(ProposalStatus.READY, call, created_at=at)
    shop.request(ProposalStatus.DECLINED, created_at=NOON)
    shop.db.commit()

    def headings(**query: object) -> list[tuple[str, int]]:
        reply = api.get("/api/v1/proposals/days", params=query, headers=manager)
        assert reply.status_code == 200, reply.text
        return [(row["date"], row["count"]) for row in reply.json()]

    assert headings(is_open=True) == [("2026-12-20", 3), ("2026-12-19", 1)]
    assert headings(q="asha") == [("2026-12-20", 3)]
    assert headings(q="nobody") == []
    assert sum(number for _, number in headings()) == count("proposals") == 5


def test_a_decision_between_two_pages_skips_and_repeats_nothing(
    shop: Shop, api: TestClient, owner: Headers
) -> None:
    ids = [str(shop.request(ProposalStatus.READY, action="log_feedback")) for _ in range(7)]
    shop.db.commit()
    seen: list[str] = []
    query: Json = {"is_open": True, "limit": 3}
    while True:
        page = api.get("/api/v1/proposals", params=query, headers=owner).json()
        seen += [row["id"] for row in page["items"]]
        if not page["next_before"]:
            break
        query["before"] = page["next_before"]
        refusal = {"version": 1, "reason": "No"}
        declined = api.post(f"/api/v1/proposals/{seen[-1]}/decline", json=refusal, headers=owner)
        assert declined.status_code == 200
        shop.request(ProposalStatus.READY)
        shop.db.commit()
    assert sorted(seen) == sorted(ids)
    assert len(seen) == len(set(seen))


@pytest.mark.parametrize(
    "path", ["proposals", "proposals/days", "proposals/open", "orders", "analytics/quality"]
)
def test_more_rows_need_no_more_queries(
    shop: Shop, app: FastAPI, api: TestClient, manager: Headers, path: str
) -> None:
    statements: list[str] = []

    def note(_: object, __: object, statement: str, *___: object) -> None:
        statements.append(statement)

    event.listen(app.state.session_factory.kw["bind"].sync_engine, "before_cursor_execute", note)
    days = {"from": str(FIRST), "to": str(LAST)}
    used = []
    for more in (1, 9):
        for _ in range(more):
            shop.order(call=shop.call(contact_id=shop.person()))
            payload = {"items": [{"product_id": str(shop.item), "quantity": 1}]}
            shop.request(ProposalStatus.READY, original_payload=payload, payload=payload)
        shop.db.commit()
        api.get(f"/api/v1/{path}", params=days if "/" not in path else {}, headers=manager)
        statements.clear()
        query = {} if path == "proposals/open" else days
        reply = api.get(f"/api/v1/{path}", params=query, headers=manager)
        assert reply.status_code == 200, reply.text
        used.append(len(statements))
    assert used[0] == used[1]


def test_the_figures_of_quality_add_up(shop: Shop, get: Get, count: Count) -> None:
    for back in (0, 1, 1, 2):
        at = NOON - back * DAY
        decide(shop, Decision.DECLINED if back == 2 else Decision.APPROVED, at)
    now = get("analytics/quality")["now"]
    assert (now["decided"], now["approved"], now["changed"]) == (4, 3, 0)
    declined = count("proposals", status="declined", **DECIDED)
    assert now["decided"] == now["approved"] + declined
