"""A business that signed up by itself gets three short calls (FR-26)."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session as DbSession

from app.calls import ending
from app.calls.browser import FREE_CALLS_USED
from app.calls.ending import FREE_CALLS
from app.calls.models import Call, CallState
from app.core.config import Settings
from app.identity.models import Business, Plan
from tests.api.browser_calls.steps import CALLS, Json, read, start, ticket_url, until_closed
from tests.api.conftest import Headers
from tests.conftest import BUSINESS_ID
from tests.db.world import build_other_business

PLAN = "/api/v1/plan"


@pytest.fixture
def free(db: DbSession) -> None:
    db.execute(update(Business).where(Business.id == BUSINESS_ID).values(plan=Plan.FREE))
    db.commit()


def use_up_all_but_one(api: TestClient, db: DbSession, person: Headers, playbook: Json) -> None:
    for _ in range(FREE_CALLS - 1):
        start(api, playbook, person)
        finish(db, CallState.COMPLETED)


def finish(db: DbSession, state: CallState) -> None:
    now = datetime.now(UTC)
    ended = {"state": state, "started_at": now - timedelta(minutes=1), "ended_at": now}
    db.execute(update(Call).values(**ended))
    db.commit()


@pytest.mark.usefixtures("free")
def test_a_call_after_the_third_is_refused_for_everyone_in_the_business(
    api: TestClient, db: DbSession, owner: Headers, manager: Headers, playbook: Json
) -> None:
    before = {"kind": "free", "call_minutes": 2, "free_calls_left": 3}
    assert api.get(PLAN, headers=owner).json() == before
    for left in (2, 1, 0):
        call = read(db, start(api, playbook, owner))
        assert call.cost_paise == 900
        finish(db, CallState.COMPLETED)
        assert api.get(PLAN, headers=manager).json() == before | {"free_calls_left": left}
    for person in (owner, manager):
        refused = api.post(CALLS, json=playbook, headers=person)
        assert refused.status_code == 409
        assert refused.json()["error"]["message"] == FREE_CALLS_USED


@pytest.mark.usefixtures("free")
def test_a_call_that_is_still_open_counts(
    api: TestClient, db: DbSession, owner: Headers, manager: Headers, playbook: Json
) -> None:
    use_up_all_but_one(api, db, owner, playbook)
    start(api, playbook, owner)
    assert api.post(CALLS, json=playbook, headers=manager).status_code == 409


@pytest.mark.usefixtures("free")
def test_an_open_call_is_used_only_once_it_has_connected(
    api: TestClient, db: DbSession, owner: Headers, playbook: Json
) -> None:
    def is_used() -> bool:
        return bool(api.get(PLAN, headers=owner).json()["free_calls_left"] == 2)

    start(api, playbook, owner)
    assert not is_used()
    db.execute(update(Call).values(state=CallState.IN_PROGRESS, started_at=datetime.now(UTC)))
    db.commit()
    assert not is_used()
    db.execute(update(Call).values(interaction_id="made-up"))
    db.commit()
    assert is_used()


@pytest.mark.usefixtures("free")
@pytest.mark.parametrize("state", [CallState.CANCELLED, CallState.NOT_REACHED])
def test_a_call_that_never_connected_does_not_count(
    api: TestClient, db: DbSession, owner: Headers, playbook: Json, state: CallState
) -> None:
    start(api, playbook, owner)
    finish(db, state)
    assert api.get(PLAN, headers=owner).json()["free_calls_left"] == 3
    for _ in range(FREE_CALLS):
        start(api, playbook, owner)
        finish(db, state)


@pytest.mark.usefixtures("free")
def test_a_free_call_has_its_own_limit(
    api: TestClient,
    db: DbSession,
    owner: Headers,
    playbook: Json,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(ending.CALL_MINUTES, Plan.FREE, 0.5 / 60)
    call_id = start(api, playbook, owner)
    with api.websocket_connect(ticket_url(api, call_id, owner)) as socket:
        _, closed = until_closed(socket)
    assert closed.reason == "time_limit"
    assert read(db, call_id).state is CallState.PROCESSING


def limit_spending(db: DbSession, paise: int) -> None:
    db.execute(update(Business).where(Business.id == BUSINESS_ID).values(spend_cap_paise=paise))
    db.commit()


@pytest.mark.usefixtures("free")
def test_a_spend_cap_of_its_own_takes_the_place_of_the_number_of_calls(
    api: TestClient, db: DbSession, owner: Headers, playbook: Json
) -> None:
    use_up_all_but_one(api, db, owner, playbook)
    start(api, playbook, owner)
    finish(db, CallState.COMPLETED)
    assert api.post(CALLS, json=playbook, headers=owner).status_code == 409
    # Three calls of ₹9 are spent, so two more fit and a third does not.
    limit_spending(db, 5_000)
    for left in (2, 1):
        assert api.get(PLAN, headers=owner).json() == {
            "kind": "free",
            "call_minutes": 2,
            "free_calls_left": left,
        }
        start(api, playbook, owner)
        finish(db, CallState.COMPLETED)
    assert api.get(PLAN, headers=owner).json()["free_calls_left"] == 0
    refused = api.post(CALLS, json=playbook, headers=owner)
    assert refused.status_code == 409
    assert "your business may spend" in refused.json()["error"]["message"]


def test_a_spend_cap_of_its_own_also_holds_on_the_full_plan(
    api: TestClient, db: DbSession, owner: Headers, playbook: Json
) -> None:
    limit_spending(db, 0)
    assert api.post(CALLS, json=playbook, headers=owner).status_code == 409


def test_the_calls_of_others_do_not_use_it_up(
    api: TestClient, db: DbSession, owner: Headers, playbook: Json, free: None
) -> None:
    build_other_business(db)
    db.commit()
    start(api, playbook, owner)


def test_a_full_plan_has_longer_calls_and_no_end(
    api: TestClient, db: DbSession, owner: Headers, playbook: Json
) -> None:
    for _ in range(FREE_CALLS + 1):
        start(api, playbook, owner)
        finish(db, CallState.COMPLETED)
    full = {"kind": "full", "call_minutes": 3, "free_calls_left": None}
    assert api.get(PLAN, headers=owner).json() == full


def test_only_staff_see_the_plan_and_anyone_the_contact(
    api: TestClient, app: FastAPI, settings: Settings
) -> None:
    assert api.get(PLAN).status_code == 401
    assert api.get("/api/v1/contact").json() == {"email": None}
    app.state.settings = settings.model_copy(update={"contact_email": "sales@example.test"})
    contact = api.get("/api/v1/contact")
    assert contact.json() == {"email": "sales@example.test"}
    assert contact.headers["access-control-allow-origin"] == "*"
    assert "access-control-allow-origin" not in api.get(PLAN).headers
