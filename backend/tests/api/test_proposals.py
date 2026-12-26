from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session as DbSession

from app.actions.models import ProposalStatus
from app.commerce.models import StockMovement, StockReason
from app.core.config import REPO_ROOT
from app.evidence.models import ValueEvidence
from app.playbooks.files import read_playbooks
from app.playbooks.models import Playbook, PlaybookVersion
from tests.api.conftest import Audit, Headers
from tests.db.world import (
    NOW,
    contact,
    new_call,
    new_proposal,
    new_utterance,
    new_value,
    product,
    save,
    user,
)

PROPOSALS, ORDERS, PRODUCTS = "/api/v1/proposals", "/api/v1/orders", "/api/v1/products"
Json = dict[str, Any]
STOCK = 10
FEEDBACK: Json = {
    "action": "log_feedback",
    "playbook": "product-feedback.yaml",
    "source": "complaint",
}
CALLBACK: Json = FEEDBACK | {"action": "request_callback", "source": "callback_on"}


@dataclass(frozen=True)
class Desk:
    """An order desk with two products in stock and one shop that calls."""

    engine: Engine
    version: UUID
    specs: dict[str, Json]
    """The project's own playbooks, by file name."""
    shop: UUID
    powder: UUID
    soap: UUID

    def items(self, quantity: int, *products: UUID) -> Json:
        chosen = products or (self.powder,)
        return {"items": [{"product_id": str(item), "quantity": quantity} for item in chosen]}

    def propose(
        self,
        payload: Json,
        *,
        action: str = "create_order",
        playbook: str = "order-desk.yaml",
        source: str = "items",
        approver: str = "manager",
        needs_review: bool = False,
        **changes: object,
    ) -> str:
        """A proposal's URL. The approver comes from the playbook used for that call."""
        rule = {"use": action, "from": source, "approve": approver}
        spec = {**self.specs[playbook], "actions": [rule], "notify": []}
        status = ProposalStatus.NEEDS_REVIEW if needs_review else ProposalStatus.READY
        with DbSession(self.engine) as session, session.begin():
            call = save(session, new_call(self.version, contact_id=self.shop, playbook_spec=spec))
            said = save(session, new_utterance(call.id))
            value = save(session, new_value(call.id, value=payload))
            evidence = ValueEvidence(field_value_id=value.id, utterance_id=said.id, call_id=call.id)
            save(session, evidence)
            proposal = save(
                session,
                new_proposal(
                    call.id,
                    status,
                    action=action,
                    original_payload=payload,
                    payload=payload,
                    **changes,
                ),
            )
            return f"{PROPOSALS}/{proposal.id}"

    def count(self, table: str) -> int:
        with self.engine.connect() as connection:
            query = text(f"SELECT count(*) FROM {table}")  # noqa: S608 - a name written in a test
            return int(connection.execute(query).scalar_one())

    def available(self) -> int:
        with self.engine.connect() as connection:
            query = text("SELECT available FROM products WHERE id = :id")
            return int(connection.execute(query, {"id": self.powder}).scalar_one())


@pytest.fixture
def desk(sync_engine: Engine) -> Desk:
    playbooks = read_playbooks(REPO_ROOT / "playbooks")
    specs = {name: spec.model_dump(mode="json", by_alias=True) for name, spec in playbooks.items()}
    spec = playbooks["order-desk.yaml"]
    with DbSession(sync_engine) as session, session.begin():
        owner = save(session, user()).id
        playbook = save(session, Playbook(key=spec.key, name=spec.name)).id
        version = PlaybookVersion(
            playbook_id=playbook,
            version=1,
            spec=specs["order-desk.yaml"],
            published_at=NOW,
            published_by=owner,
        )
        powder = save(session, product(name="Washing powder 1 kg")).id
        soap = save(session, product(name="Soap bar")).id
        for item in (powder, soap):
            opening = StockMovement(
                product_id=item,
                change=STOCK,
                reason=StockReason.OPENING_STOCK,
                imported_by=owner,
            )
            save(session, opening)
        return Desk(
            engine=sync_engine,
            version=save(session, version).id,
            specs=specs,
            shop=save(session, contact(name="Asha Stores")).id,
            powder=powder,
            soap=soap,
        )


@pytest.fixture
def act(api: TestClient, manager: Headers) -> Callable[..., Response]:
    """Approves or declines as the manager."""

    def send(url: str, decision: str = "approve", version: int = 1) -> Response:
        reason = {"reason": "Wrong shop"} if decision == "decline" else {}
        response: Response = api.post(
            f"{url}/{decision}", headers=manager, json={"version": version} | reason
        )
        return response

    return send


Act = Callable[..., Response]


def test_the_inbox_shows_what_was_said_and_what_approval_would_do(
    api: TestClient, manager: Headers, desk: Desk
) -> None:
    url = desk.propose(desk.items(4))
    [listed] = api.get(PROPOSALS, headers=manager, params={"status": "ready"}).json()["items"]
    assert (url.endswith(listed["id"]), listed["contact_name"]) == (True, "Asha Stores")
    assert api.get(PROPOSALS, headers=manager, params={"status": "declined"}).json()["items"] == []

    shown = api.get(url, headers=manager).json()
    assert shown["approver"] == "manager"
    assert shown["preview"]["effects"] == [
        {
            "item_id": str(desk.powder),
            "label": "Washing powder 1 kg",
            "unit": "packet",
            "before": 10,
            "after": 6,
        }
    ]
    [value] = shown["values"]
    assert value["status"] == "needs_review"
    assert [quote["text"] for quote in value["quotes"]] == ["दस पैकेट"]


def test_the_effects_follow_the_lines_of_the_request(
    api: TestClient, manager: Headers, desk: Desk
) -> None:
    for items in ((desk.powder, desk.soap), (desk.soap, desk.powder)):
        shown = api.get(desk.propose(desk.items(1, *items)), headers=manager).json()
        assert [each["item_id"] for each in shown["preview"]["effects"]] == [*map(str, items)]


def test_approval_creates_the_order_and_moves_stock_once(
    api: TestClient, manager: Headers, desk: Desk, act: Act, audit: Audit
) -> None:
    url = desk.propose(desk.items(4, desk.powder, desk.soap))
    first, second = act(url), act(url)
    assert first.status_code == 200
    assert first.json() == second.json()
    assert first.json()["preview"] is None

    [order] = api.get(ORDERS, headers=manager).json()["items"]
    assert url.endswith(order["proposal_id"])
    assert [(line["product_name"], line["quantity"], line["unit"]) for line in order["lines"]] == [
        ("Soap bar", 4, "packet"),
        ("Washing powder 1 kg", 4, "packet"),
    ]
    assert api.get(f"{ORDERS}/{order['id']}", headers=manager).json() == order
    movements = api.get(f"{PRODUCTS}/{desk.powder}/movements", headers=manager).json()["items"]
    assert [(movement["change"], movement["proposal_id"]) for movement in movements] == [
        (-4, order["proposal_id"]),
        (STOCK, None),
    ]
    assert desk.available() == 6
    assert audit() == [("proposal.approved", {"version": 1})]


def test_two_managers_approving_at_once_create_one_order(desk: Desk, act: Act) -> None:
    url = desk.propose(desk.items(4))
    with ThreadPoolExecutor(6) as pool:
        responses = list(pool.map(lambda _: act(url), range(6)))
    assert {response.status_code for response in responses} == {200}
    assert len({response.json()["decision"]["created_at"] for response in responses}) == 1
    assert (desk.count("orders"), desk.available()) == (1, 6)


def test_approve_and_decline_at_once_have_one_winner(desk: Desk, act: Act) -> None:
    url = desk.propose(desk.items(4))
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda decision: act(url, decision), ["approve", "decline"]))
    assert sorted(response.status_code for response in responses) == [200, 409]
    assert desk.count("approvals") == 1


def test_two_orders_for_the_last_items_cannot_both_win(desk: Desk, act: Act) -> None:
    # Opposite product orders would deadlock if stock were locked in the order given.
    urls = [
        desk.propose(desk.items(STOCK, desk.powder, desk.soap)),
        desk.propose(desk.items(STOCK, desk.soap, desk.powder)),
    ]
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(act, urls))
    assert sorted(response.status_code for response in responses) == [200, 409]
    [refused] = [response for response in responses if response.status_code == 409]
    assert "Washing powder 1 kg: only 0 packet available." in refused.json()["error"]["message"]
    assert (desk.count("orders"), desk.available()) == (1, 0)


def test_a_failed_approval_leaves_nothing_behind(
    api: TestClient, manager: Headers, desk: Desk, act: Act, audit: Audit
) -> None:
    url = desk.propose(desk.items(STOCK + 1))
    assert act(url).status_code == 409
    assert api.get(url, headers=manager).json()["status"] == "ready"
    assert audit() == []
    assert (desk.count("approvals"), desk.count("orders"), desk.available()) == (0, 0, STOCK)


def test_a_crash_after_the_decision_rolls_everything_back(
    desk: Desk, act: Act, monkeypatch: pytest.MonkeyPatch
) -> None:
    def crash(**_: object) -> None:
        raise RuntimeError

    url = desk.propose(desk.items(1))
    monkeypatch.setattr("app.commerce.fulfilment.OrderLine", crash)
    assert act(url).status_code == 500
    counts = [desk.count(table) for table in ("approvals", "orders", "order_lines")]
    assert (counts, desk.available()) == ([0, 0, 0], STOCK)


def test_an_unclear_proposal_needs_a_correction_first(
    api: TestClient, manager: Headers, desk: Desk, act: Act, audit: Audit
) -> None:
    unclear = {"items": [{"product_id": None, "quantity": 4}]}
    url = desk.propose(unclear, needs_review=True)
    assert api.get(url, headers=manager).json()["preview"] is None
    assert act(url).status_code == 409

    edit = {"version": 1, "payload": desk.items(3)}
    fixed = api.put(url, headers=manager, json=edit).json()
    assert (fixed["status"], fixed["version"]) == ("ready", 2)
    assert fixed["original_payload"] == unclear
    [change] = fixed["edits"]
    assert (change["before"], change["after"]) == (unclear, desk.items(3))
    assert (change["from_version"], change["edited_by"]) == (1, "manager@example.test")

    # Someone still looking at version 1 can neither approve nor overwrite the correction.
    assert act(url, version=1).status_code == 409
    assert api.put(url, headers=manager, json=edit).status_code == 409
    assert act(url, version=2).status_code == 200
    assert desk.available() == STOCK - 3
    assert audit() == [
        ("proposal.edited", {"version": 2}),
        ("proposal.approved", {"version": 2}),
    ]


@pytest.mark.parametrize(
    "items",
    [
        [],
        [{"quantity": 1}],
        [{"product_id": "powder", "quantity": 0}],
        [{"product_id": "powder", "quantity": 1.5}],
        [{"product_id": "powder", "quantity": 1, "price": 1}],
        [{"product_id": "powder", "quantity": 1}] * 2,
        [{"product_id": "01a2a977-5582-724c-bd1b-5afc1eabd455", "quantity": 1}],
    ],
)
def test_an_edit_must_be_complete_and_valid(
    api: TestClient, manager: Headers, desk: Desk, items: list[Json]
) -> None:
    url = desk.propose(desk.items(1))
    known = [
        item | {"product_id": str(desk.powder)} if item.get("product_id") == "powder" else item
        for item in items
    ]
    edit = {"version": 1, "payload": {"items": known}}
    assert api.put(url, headers=manager, json=edit).status_code == 422
    assert api.get(url, headers=manager).json()["version"] == 1


def test_a_declined_proposal_stays_declined(
    api: TestClient, manager: Headers, desk: Desk, act: Act
) -> None:
    url = desk.propose(desk.items(1), needs_review=True)
    assert api.post(f"{url}/decline", headers=manager, json={"version": 1}).status_code == 422
    first, second = act(url, "decline"), act(url, "decline")
    assert first.json() == second.json()
    assert first.json()["decision"]["reason"] == "Wrong shop"
    assert act(url).status_code == 409
    edit = {"version": 1, "payload": desk.items(2)}
    assert api.put(url, headers=manager, json=edit).status_code == 409


def test_an_owner_only_action_refuses_a_manager(
    api: TestClient, owner: Headers, desk: Desk, act: Act
) -> None:
    url = desk.propose(desk.items(1), approver="owner")
    assert (act(url).status_code, act(url, "decline").status_code) == (403, 403)
    assert api.post(f"{url}/approve", headers=owner, json={"version": 1}).status_code == 200


def test_a_similar_recent_order_is_a_warning_not_a_block(
    api: TestClient, manager: Headers, desk: Desk, act: Act
) -> None:
    def warnings(url: str) -> list[str]:
        shown: list[str] = api.get(url, headers=manager).json()["preview"]["warnings"]
        return shown

    first = desk.propose(desk.items(1))
    assert act(first).status_code == 200
    old = desk.propose(desk.items(1, desk.soap), created_at=NOW - timedelta(days=9))
    assert warnings(old) == []
    second = desk.propose(desk.items(2))
    assert "Possible duplicate" in warnings(second)[0]
    assert warnings(desk.propose(desk.items(1, desk.soap))) == []
    assert act(second).status_code == 200


def test_a_stock_correction_moves_stock_without_an_order(desk: Desk, act: Act) -> None:
    payload = {"items": [{"product_id": str(desk.powder), "change": 5}]}
    assert act(desk.propose(payload, action="adjust_stock")).status_code == 200
    assert (desk.available(), desk.count("orders")) == (STOCK + 5, 0)


def test_an_action_without_an_executor_only_records_the_decision(desk: Desk, act: Act) -> None:
    url = desk.propose({"comment": "अच्छी खुशबू"}, **FEEDBACK)
    approved = act(url)
    assert (approved.status_code, approved.json()["status"]) == (200, "approved")
    assert (desk.count("approvals"), desk.available()) == (1, STOCK)


def test_the_playbooks_limits_hold_for_edits_and_approvals(
    api: TestClient, manager: Headers, desk: Desk, act: Act
) -> None:
    too_many = desk.items(1001)
    assert act(desk.propose(too_many)).status_code == 422
    edit = {"version": 1, "payload": too_many}
    assert api.put(desk.propose(desk.items(1)), headers=manager, json=edit).status_code == 422
    assert act(desk.propose({"comment": "a" * 501}, **FEEDBACK)).status_code == 422


@pytest.mark.parametrize(
    ("day", "status"),
    [("2026-12-24", 422), ("2026-12-25", 200), ("2027-01-08", 200), ("2027-01-09", 422)],
)
def test_a_callback_date_counts_from_the_call(desk: Desk, act: Act, day: str, status: int) -> None:
    assert act(desk.propose({"callback_on": day}, **CALLBACK)).status_code == status


def test_a_proposal_from_an_outdated_playbook_can_be_seen_and_declined(
    api: TestClient, owner: Headers, desk: Desk
) -> None:
    desk.specs["order-desk.yaml"] = {"retired": True}
    url = desk.propose(desk.items(1), approver="owner")
    assert api.get(url, headers=owner).json()["approver"] == "owner"
    assert api.post(f"{url}/approve", headers=owner, json={"version": 1}).status_code == 409
    refusal = {"version": 1, "reason": "Old format"}
    assert api.post(f"{url}/decline", headers=owner, json=refusal).status_code == 200
