"""What becomes of an order after its approval, and when it is needed."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, func, select, update
from sqlalchemy.orm import Session as DbSession

from app.actions.models import Decision, ProposalStatus
from app.calls.models import Call
from app.commerce.models import Order, OrderLine, OrderStep, StockMovement
from app.core import quotas
from app.core.schemas import IST
from app.evidence.models import FieldValue, ValueEvidence, ValueStatus
from app.identity.models import User
from app.notifications.models import Notification
from tests.api.conftest import Audit, Headers
from tests.db.world import (
    build_world,
    contact,
    new_approval,
    new_call,
    new_proposal,
    new_utterance,
    new_value,
    save,
)

ORDERS = "/api/v1/orders"
Json = dict[str, Any]
COLLECTED = {"way": "collected", "supervisor": "Meera"}
NEEDED_BY = {"key": "needed_by", "type": "date"}
SPEC: Json = {
    "fields": [{"key": "items", "type": "line_items"}, NEEDED_BY],
    "actions": [{"use": "create_order", "from": "items", "approve": "manager"}],
}


def in_days(days: int) -> str:
    return (datetime.now(IST).date() + timedelta(days=days)).isoformat()


@dataclass(frozen=True)
class Shop:
    engine: Engine
    version: UUID
    product: UUID
    owner: UUID

    def order(self, name: str, *days: tuple[str, str, bool], spec: Json = SPEC) -> str:
        """`days` are answers about a day: the question, the answer, and whether it was checked."""
        with DbSession(self.engine) as db, db.begin():
            person = save(db, contact(name=name)).id
            call = save(db, new_call(self.version, contact_id=person, playbook_spec=spec)).id
            said = save(db, new_utterance(call)).id
            for key, value, is_checked in days:
                field = save(db, new_value(call, field_key=key, value=value))
                evidence = ValueEvidence(
                    field_value_id=field.id, utterance_id=said, call_id=call, quote="दस"
                )
                save(db, evidence)
                if is_checked:
                    field.status, field.confirmed_by_utterance_id = ValueStatus.VERIFIED, said
                    db.flush()
            proposal = save(db, new_proposal(call, ProposalStatus.APPROVED)).id
            approval = save(db, new_approval(proposal, Decision.APPROVED, self.owner)).id
            order = save(db, Order(approval_id=approval)).id
            line = {"product_id": self.product, "quantity": 4, "unit": "piece"}
            save(db, OrderLine(order_id=order, **line))
            return str(order)

    def count(self, table: type) -> int:
        with DbSession(self.engine) as db:
            return db.scalar(select(func.count()).select_from(table)) or 0


@pytest.fixture
def shop(sync_engine: Engine) -> Shop:
    """Its world has one order of its own, which is ready."""
    with DbSession(sync_engine) as db, db.begin():
        world = build_world(db)
    return Shop(sync_engine, world.published, world.product, world.owner)


Move = Callable[..., Any]


@pytest.fixture
def move(api: TestClient, manager: Headers) -> Move:
    def send(order: str, stage: str, seen: int) -> Any:  # noqa: ANN401
        body: Json = {"stage": stage, "seen_steps": seen}
        if stage == "handed_over":
            body["dispatch"] = COLLECTED
        return api.post(f"{ORDERS}/{order}/steps", headers=manager, json=body)

    return send


def test_an_order_says_who_what_when_and_who_approved(
    api: TestClient, owner: Headers, shop: Shop
) -> None:
    order = shop.order("Asha Stores", ("needed_by", in_days(2), True))
    shown = api.get(f"{ORDERS}/{order}", headers=owner).json()
    assert (shown["contact_name"], shown["needed_by"]) == ("Asha Stores", in_days(2))
    assert (shown["stage"], shown["steps"], shown["needed_by_unclear"]) == ("to_prepare", [], False)
    with DbSession(shop.engine) as db, db.begin():
        assert str(db.get_one(Call, UUID(shown["call_id"])).contact_id) == shown["contact_id"]
        approver = db.get_one(User, shop.owner)
        assert shown["approved_by"] == approver.email
        approver.name = "Meera"
    assert api.get(f"{ORDERS}/{order}", headers=owner).json()["approved_by"] == "Meera"


def test_each_step_is_kept_with_who_took_it_and_a_wrong_one_is_undone_by_another(
    shop: Shop, move: Move, audit: Audit
) -> None:
    order = shop.order("Asha Stores")
    before = shop.count(StockMovement), shop.count(Notification)
    for seen, stage in enumerate(("ready", "handed_over", "ready", "to_prepare")):
        moved = move(order, stage, seen)
        assert (moved.status_code, moved.json()["stage"]) == (200, stage)
    steps = moved.json()["steps"]
    assert [step["stage"] for step in steps] == ["ready", "handed_over", "ready", "to_prepare"]
    assert {step["set_by"] for step in steps} == {"manager@example.test"}
    assert (shop.count(StockMovement), shop.count(Notification)) == before
    assert audit().count(("order.stage_set", {"stage": "ready"})) == 2


def test_an_order_can_be_handed_over_at_once(shop: Shop, move: Move) -> None:
    assert move(shop.order("Asha Stores"), "handed_over", 0).json()["stage"] == "handed_over"


def test_a_second_click_adds_nothing_and_an_outdated_page_is_refused(
    shop: Shop, move: Move
) -> None:
    order = shop.order("Asha Stores")
    assert move(order, "ready", 0).json() == move(order, "ready", 0).json()
    refused = move(order, "handed_over", 0)
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "stale_version")
    assert len(move(order, "ready", 1).json()["steps"]) == 1


def test_two_people_at_once_take_one_step(shop: Shop, move: Move) -> None:
    order = shop.order("Asha Stores")
    before = shop.count(OrderStep)
    with ThreadPoolExecutor(2) as pool:
        moved = list(pool.map(lambda stage: move(order, stage, 0), ["ready", "handed_over"]))
    assert sorted(response.status_code for response in moved) == [200, 409]
    assert shop.count(OrderStep) == before + 1


@pytest.mark.parametrize(
    "body",
    [
        {"stage": "cancelled", "seen_steps": 0},
        {"stage": "ready"},
        {"stage": "ready", "seen_steps": -1},
        {"stage": "ready", "seen_steps": 0, "set_by": str(UUID(int=1))},
    ],
)
def test_an_odd_step_is_refused(api: TestClient, manager: Headers, shop: Shop, body: Json) -> None:
    order = shop.order("Asha Stores")
    assert api.post(f"{ORDERS}/{order}/steps", headers=manager, json=body).status_code == 422


def test_steps_have_a_limit(shop: Shop, move: Move, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(quotas.MAX_ROWS, "order_steps", shop.count(OrderStep) + 1)
    order = shop.order("Asha Stores")
    assert move(order, "ready", 0).status_code == 200
    assert move(order, "handed_over", 1).status_code == 409


def test_orders_are_found_and_counted_by_stage_and_by_when_they_are_needed(
    api: TestClient, manager: Headers, shop: Shop, move: Move
) -> None:
    late = shop.order("Late", ("needed_by", in_days(-1), True))
    today = shop.order("Today", ("needed_by", in_days(0), True))
    shop.order("Later", ("needed_by", in_days(1), True))
    shop.order("Unclear", ("needed_by", in_days(-1), False))
    gone = shop.order("Gone", ("needed_by", in_days(-1), True))
    move(today, "ready", 0)
    move(gone, "handed_over", 0)

    def named(**query: str) -> list[str]:
        items = api.get(ORDERS, headers=manager, params=query).json()["items"]
        return [item["contact_name"] for item in items]

    counts = api.get(f"{ORDERS}/open", headers=manager).json()
    assert counts == {"to_prepare": 3, "ready": 2, "late": 1, "due_today": 1}
    attention = api.get("/api/v1/analytics/attention", headers=manager).json()
    assert (attention["late_orders"], attention["orders_due_today"]) == (1, 1)
    assert named(stage="to_prepare") == ["Unclear", "Later", "Late"]
    assert len(named(stage="ready")) == counts["ready"]
    assert named(stage="handed_over") == ["Gone"]
    assert named(due="late") == ["Late"]
    assert named(due="today") == ["Today"]
    shown = api.get(f"{ORDERS}/{late}", headers=manager).json()
    assert named(proposal=shown["proposal_id"]) == ["Late"]
    assert named(proposal=str(uuid4())) == []


LATER, SOONER = in_days(5), in_days(3)
VISIT = {"key": "last_visit", "type": "date"}


@pytest.mark.parametrize(
    ("fields", "days", "needed_by", "is_unclear"),
    [
        ([NEEDED_BY], [], None, False),
        ([NEEDED_BY], [("needed_by", SOONER, False)], None, True),
        # A drafted playbook may call it something else.
        ([VISIT], [("last_visit", SOONER, True)], SOONER, False),
        ([NEEDED_BY, VISIT], [("needed_by", LATER, True), ("last_visit", SOONER, True)], LATER, 0),
        # Nobody can tell which of these is meant.
        (
            [VISIT, {"key": "party", "type": "date"}],
            [("party", LATER, True), ("last_visit", SOONER, True)],
            None,
            False,
        ),
        # What an action takes is that action's own day.
        ([{"key": "callback_on", "type": "date"}], [("callback_on", SOONER, True)], None, False),
        ([{"key": "asked_by", "type": "text"}], [("asked_by", "Ramesh", True)], None, False),
    ],
)
def test_the_day_comes_only_from_a_checked_answer_about_a_day(
    api: TestClient,
    manager: Headers,
    shop: Shop,
    fields: list[Json],
    days: list[tuple[str, str, bool]],
    needed_by: str | None,
    is_unclear: bool,
) -> None:
    callback = {"use": "request_callback", "from": "callback_on", "approve": "manager"}
    order = shop.order("Asha Stores", *days, spec={"fields": fields, "actions": [callback]})
    shown = api.get(f"{ORDERS}/{order}", headers=manager).json()
    assert (shown["needed_by"], shown["needed_by_unclear"]) == (needed_by, is_unclear)


def test_an_order_whose_call_was_deleted_keeps_its_steps(
    api: TestClient, manager: Headers, shop: Shop, move: Move
) -> None:
    order = shop.order("Asha Stores", ("needed_by", in_days(1), True))
    move(order, "ready", 0)
    shown = api.get(f"{ORDERS}/{order}", headers=manager).json()
    with DbSession(shop.engine) as db, db.begin():
        answers = FieldValue.call_id == UUID(shown["call_id"])
        ids = select(FieldValue.id).where(answers)
        clear = {"status": ValueStatus.NEEDS_REVIEW, "confirmed_by_utterance_id": None}
        db.execute(update(FieldValue).where(answers).values(clear))
        db.execute(delete(ValueEvidence).where(ValueEvidence.field_value_id.in_(ids)))
        db.execute(delete(FieldValue).where(answers))
    shown = api.get(f"{ORDERS}/{order}", headers=manager).json()
    assert (shown["needed_by"], shown["stage"], len(shown["steps"])) == (None, "ready", 1)
