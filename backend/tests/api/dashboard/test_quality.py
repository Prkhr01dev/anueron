from datetime import timedelta

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session as DbSession

from app.actions.models import Approval, Decision, Proposal, ProposalEdit, ProposalStatus
from app.dashboard.service import changed_fields
from app.evidence.models import ValueStatus
from app.identity.models import Business, Plan
from app.sarvam.models import UsageEvent
from tests.api.conftest import Headers
from tests.api.dashboard.conftest import DAY, FIRST, LAST, NOON, Count, Get, Json, Shop
from tests.db.world import new_value, save

PERIOD = {"from": str(FIRST), "to": str(LAST)}
DECIDED = {"decided_from": str(FIRST), "decided_to": str(LAST)}


def test_no_data_at_all(shop: Shop, get: Get, owner: Headers) -> None:
    empty = {
        "values": [{"status": status, "values": 0} for status in ValueStatus],
        "approved": 0,
        "changed": 0,
        "decided": 0,
        "median_seconds_to_decide": None,
    }
    assert get("analytics/quality", owner) == {
        "respondents": "Simulated respondents",
        "now": empty,
        "previous": empty,
        "changed_fields": [],
        "costs": {"calls_paise": 0, "models_paise": 0, "spent_paise": 0, "cap_paise": 0},
    }


def test_values_by_what_became_of_them(shop: Shop, get: Get, count: Count) -> None:
    call = shop.call()
    states = (ValueStatus.NEEDS_REVIEW, ValueStatus.NEEDS_REVIEW, ValueStatus.REFUSED)
    for number, status in enumerate(states):
        value = None if status is ValueStatus.REFUSED else "x"
        save(shop.db, new_value(call, field_key=f"key_{number}", status=status, value=value))
    before = shop.call(started_at=NOON - 3 * DAY)
    save(shop.db, new_value(before, status=ValueStatus.NOT_STATED, value=None))
    shown = get("analytics/quality")
    now, previous = (
        {row["status"]: row["values"] for row in shown[period]["values"]}
        for period in ("now", "previous")
    )
    assert now == {"verified": 0, "needs_review": 2, "not_stated": 0, "refused": 1}
    assert previous["not_stated"] == 1
    assert count("calls", value_status="needs_review", **PERIOD) == 1


def decide(shop: Shop, minutes: int, after: Json | None = None) -> None:
    """An approval that long after the request, changed first when `after` is given."""
    before = {"items": [{"product_id": str(shop.item), "quantity": 1}]}
    proposal = Proposal(
        call_id=shop.call(),
        action="create_order",
        original_payload=before,
        payload=before,
        status=ProposalStatus.READY,
        warnings=[],
        created_at=NOON,
    )
    save(shop.db, proposal)
    if after:
        edit = {"from_version": 1, "before": before, "after": after, "edited_by": shop.owner}
        proposal.payload, proposal.version = after, 2
        save(shop.db, ProposalEdit(proposal_id=proposal.id, **edit))
    proposal.status = ProposalStatus.APPROVED
    shop.db.flush()
    approval = Approval(
        proposal_id=proposal.id,
        proposal_version=proposal.version,
        decision=Decision.APPROVED,
        decided_by=shop.owner,
        original_payload=before,
        final_payload=after or before,
        created_at=NOON + timedelta(minutes=minutes),
    )
    save(shop.db, approval)


def test_changes_and_time_to_decide(shop: Shop, get: Get, count: Count) -> None:
    item = str(shop.item)
    decide(shop, 1)
    decide(shop, 2, {"items": [{"product_id": item, "quantity": 5}]})
    decide(shop, 3, {"items": [{"product_id": item, "quantity": 6}]})
    decide(shop, 60, {"items": [{"product_id": item, "quantity": 1}, {"product_id": "x"}]})
    shown = get("analytics/quality")
    now = shown["now"]
    assert (now["decided"], now["approved"], now["changed"]) == (4, 4, 3)
    assert now["median_seconds_to_decide"] is None
    assert shown["changed_fields"] == [
        {"field": "quantity", "requests": 2},
        {"field": "items", "requests": 1},
    ]
    assert count("proposals", is_changed=True, **DECIDED) == 3
    assert count("proposals", status="approved", **DECIDED) == 4
    decide(shop, 60)
    assert get("analytics/quality")["now"]["median_seconds_to_decide"] == 180


@pytest.mark.parametrize(
    ("before", "after", "changed"),
    [
        ({"a": 1}, {"a": 1}, set()),
        ({"a": 1, "b": 2}, {"a": 1, "b": 3}, {"b"}),
        ({"a": 1}, {"a": 1, "b": None}, set()),
        ({"items": [{"q": 1}, {"q": 2}]}, {"items": [{"q": 1}, {"q": 3}]}, {"q"}),
        ({"items": [{"q": 1}]}, {"items": []}, {"items"}),
        ({"items": ["x"]}, {"items": ["y"]}, {"items"}),
    ],
)
def test_the_names_of_what_was_changed(before: object, after: object, changed: set[str]) -> None:
    assert changed_fields(before, after) == changed


def test_costs_are_for_the_owner(shop: Shop, get: Get, owner: Headers, db: DbSession) -> None:
    call = shop.call(cost_paise=300)
    shop.call(cost_paise=1000, started_at=NOON - 90 * DAY)
    for about, cost in ((call, 20), (None, 7)):
        paid = {"model": "test", "prompt_version": "v1", "cost_paise": cost, "created_at": NOON}
        save(db, UsageEvent(call_id=about, **paid))
    assert get("analytics/quality")["costs"] is None
    costs = get("analytics/quality", owner)["costs"]
    assert costs == {"calls_paise": 300, "models_paise": 27, "spent_paise": 1327, "cap_paise": 0}
    # A request to a model that belongs to no call belongs to no playbook either.
    filtered = get("analytics/quality", owner, playbook=str(shop.playbook))["costs"]
    assert (filtered["models_paise"], filtered["spent_paise"]) == (20, 1327)

    db.execute(update(Business).values(plan=Plan.FREE))
    db.commit()
    assert get("analytics/quality", owner)["costs"] is None
