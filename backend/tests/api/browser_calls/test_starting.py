from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session as DbSession
from starlette.testclient import WebSocketDenialResponse

from app.calls import ending
from app.calls.models import Call, CallState
from app.core.config import Settings
from app.identity.models import User
from tests.api.browser_calls.steps import CALLS, Json, ask_url, jobs, read, start, ticket_url
from tests.api.conftest import ORIGIN, Headers
from tests.fake_sarvam import (
    INTERACTION,
)


def shift(db: DbSession, call_id: UUID, **times: datetime) -> None:
    db.execute(update(Call).where(Call.id == call_id).values(**times))
    db.commit()


def refused(api: TestClient, url: str, headers: Headers | None = None) -> int:
    with (
        pytest.raises(WebSocketDenialResponse) as denied,
        api.websocket_connect(url, headers=headers or {}),
    ):
        pass
    status: int = denied.value.status_code
    return status


def test_starting_reserves_the_worst_case(
    api: TestClient, manager: Headers, playbook: Json, db: DbSession, spec: Json
) -> None:
    started = api.post(CALLS, json=playbook, headers=manager).json()
    assert started["base_url"] == f"{ORIGIN}{CALLS}/{started['id']}/sdk/"
    call = read(db, UUID(started["id"]))
    assert (call.state, call.cost_paise, call.playbook_spec) == (CallState.QUEUED, 2250, spec)


def test_a_ticket_works_once(api: TestClient, owner: Headers, playbook: Json) -> None:
    url = ticket_url(api, start(api, playbook, owner), owner)
    with api.websocket_connect(url) as socket:
        socket.receive_json()
        assert refused(api, url) == 401
    assert refused(api, url) == 401


def test_a_new_ticket_replaces_the_old_one(api: TestClient, owner: Headers, playbook: Json) -> None:
    call_id = start(api, playbook, owner)
    old, new = (ticket_url(api, call_id, owner) for _ in range(2))
    assert refused(api, old) == 401
    with api.websocket_connect(new) as socket:
        socket.receive_json()


def test_a_ticket_expires(api: TestClient, owner: Headers, playbook: Json, db: DbSession) -> None:
    call_id = start(api, playbook, owner)
    url = ticket_url(api, call_id, owner)
    shift(db, call_id, created_at=datetime.now(UTC) - timedelta(minutes=2, seconds=1))
    assert refused(api, url) == 401
    assert ask_url(api, call_id, owner).status_code == 409


@pytest.mark.parametrize("ticket", ["", "wrong", "\u0915", "x" * 5000])
def test_a_made_up_ticket_is_refused(api: TestClient, ticket: str) -> None:
    assert refused(api, f"{CALLS}/ws?ticket={ticket}") == 401


@pytest.mark.parametrize("origin", ["https://evil.test", "http://anueron.test", "null", ""])
def test_another_site_cannot_connect(
    api: TestClient, owner: Headers, playbook: Json, db: DbSession, origin: str
) -> None:
    call_id = start(api, playbook, owner)
    assert refused(api, ticket_url(api, call_id, owner), {"Origin": origin}) == 403
    assert db.get_one(Call, call_id).state is CallState.QUEUED


@pytest.mark.parametrize("change", [{"is_active": False}, {"role": "demo"}])
def test_a_removed_tester_cannot_use_their_ticket(
    api: TestClient, manager: Headers, playbook: Json, db: DbSession, change: Json
) -> None:
    url = ticket_url(api, start(api, playbook, manager), manager)
    db.execute(update(User).where(User.email == "manager@example.test").values(**change))
    db.commit()
    assert refused(api, url) == 401


def test_nobody_else_can_open_a_testers_call(
    api: TestClient, owner: Headers, manager: Headers, playbook: Json
) -> None:
    call_id = start(api, playbook, manager)
    assert ask_url(api, call_id, owner).status_code == 404


def test_a_person_has_one_call_at_a_time(
    api: TestClient, owner: Headers, manager: Headers, playbook: Json, db: DbSession
) -> None:
    with api.websocket_connect(ticket_url(api, start(api, playbook, owner), owner)) as socket:
        socket.receive_json()
        assert api.post(CALLS, json=playbook, headers=owner).status_code == 409
        start(api, playbook, manager)


def test_a_new_call_replaces_one_that_never_connected(
    api: TestClient, owner: Headers, manager: Headers, playbook: Json, db: DbSession
) -> None:
    others, given_up = start(api, playbook, manager), start(api, playbook, owner)
    url = ticket_url(api, given_up, owner)
    start(api, playbook, owner)
    call = read(db, given_up)
    assert (call.state, call.cost_paise) == (CallState.CANCELLED, 0)
    assert refused(api, url) == 401
    assert read(db, others).state is CallState.QUEUED


@pytest.mark.parametrize("version", [2, 0])
def test_an_unknown_version_cannot_be_tested(
    api: TestClient, owner: Headers, playbook: Json, version: int
) -> None:
    response = api.post(CALLS, json=playbook | {"version": version}, headers=owner)
    assert response.status_code == (422 if version == 0 else 404)


def test_the_kill_switch_stops_every_step(
    api: TestClient, app: FastAPI, owner: Headers, playbook: Json, settings: Settings, db: DbSession
) -> None:
    call_id = start(api, playbook, owner)
    url = ticket_url(api, call_id, owner)
    app.state.settings = settings.model_copy(update={"calls_enabled": False})
    assert api.post(CALLS, json=playbook, headers=owner).status_code == 409
    assert ask_url(api, call_id, owner).status_code == 409
    assert refused(api, url) == 409
    assert db.get_one(Call, call_id).state is CallState.QUEUED


def test_calls_need_the_sarvam_settings(
    api: TestClient, app: FastAPI, owner: Headers, playbook: Json
) -> None:
    app.state.voice_agents = None
    response = api.post(CALLS, json=playbook, headers=owner)
    assert response.status_code == 409
    assert "not set up" in response.json()["error"]["message"]


def test_people_hear_before_they_start_that_no_call_can(
    api: TestClient, app: FastAPI, owner: Headers, playbook: Json, settings: Settings
) -> None:
    assert api.get(CALLS, headers=owner).json() == {"why_not": None}
    agents, app.state.voice_agents = app.state.voice_agents, None
    not_set_up = api.get(CALLS, headers=owner).json()["why_not"]
    app.state.voice_agents = agents
    app.state.settings = settings.model_copy(update={"calls_enabled": False})
    switched_off = api.get(CALLS, headers=owner).json()["why_not"]
    assert "switched off" in switched_off
    # The names of settings mean nothing to the people who read this.
    assert "_" not in not_set_up + switched_off
    refusal = api.post(CALLS, json=playbook, headers=owner)
    assert (refusal.status_code, refusal.json()["error"]["message"]) == (409, switched_off)


def test_two_testers_cannot_pass_the_cap_together(
    api: TestClient,
    app: FastAPI,
    owner: Headers,
    manager: Headers,
    playbook: Json,
    settings: Settings,
) -> None:
    app.state.settings = settings.model_copy(update={"spend_cap_paise": 2250 * 2 - 1})
    with ThreadPoolExecutor() as pool:
        answers = pool.map(
            lambda who: api.post(CALLS, json=playbook, headers=who).status_code, [owner, manager]
        )
    assert sorted(answers) == [201, 409]


def test_a_stopped_server_leaves_the_call_to_be_settled(
    api: TestClient, owner: Headers, manager: Headers, playbook: Json, db: DbSession
) -> None:
    connected, waiting = start(api, playbook, owner), start(api, playbook, manager)
    began = datetime.now(UTC) - timedelta(minutes=7)
    live = {"state": CallState.IN_PROGRESS, "started_at": began}
    db.execute(update(Call).where(Call.id == connected).values(**live, interaction_id=INTERACTION))
    db.execute(update(Call).where(Call.id == waiting).values(**live))
    db.commit()
    start(api, playbook, owner)
    call = read(db, connected)
    assert (call.state, call.cost_paise) == (CallState.PROCESSING, 2250)
    assert call.ended_at == began + ending.CALL_LIMIT
    assert jobs(db, connected) == ["fetch_recording"]
    call = read(db, waiting)
    assert (call.state, call.cost_paise) == (CallState.NOT_REACHED, 350)


@pytest.mark.parametrize(
    ("seconds", "paise"), [(0.2, 450), (60, 450), (60.1, 900), (300, 2250), (301, 2250)]
)
def test_a_started_minute_is_paid(seconds: float, paise: int) -> None:
    assert ending.cost_of(timedelta(seconds=seconds)) == paise
