"""While phones are not dialled, the people of a run are called in the browser."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import func, update
from sqlalchemy.orm import Session as DbSession
from starlette.testclient import WebSocketDenialResponse

from app.calls.models import Call, CallState, Direction
from app.contacts.models import Consent
from app.core.config import Settings
from app.playbooks.disclosure import spoken_opening
from app.playbooks.spec import PlaybookSpec
from tests.api.browser_calls.steps import CALLS, ticket_url
from tests.api.conftest import Headers
from tests.api.runs.steps import AddPerson, Json, Runs, counts, saved_calls
from tests.fake_sarvam import FakeSarvam


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"outbound_number_declared": False})


@pytest.fixture
def run(runs: Runs, add_person: AddPerson) -> Json:
    """One person, waiting for a browser call."""
    add_person("Asha")
    return runs.launch(message="We are closed on Sunday")


def call(api: TestClient, run: Json, who: Headers, **changes: object) -> Response:
    person = api.get(f"/api/v1/runs/{run['id']}/people", headers=who).json()["items"][0]
    body = {
        "playbook_id": run["playbook_id"],
        "version": run["playbook_version"],
        "run_person": {"run_id": run["id"], "contact_id": person["id"]},
    }
    response: Response = api.post(CALLS, json=body | changes, headers=who)
    return response


def end(db: DbSession, state: CallState) -> None:
    db.execute(update(Call).where(Call.state != CallState.CANCELLED).values(state=state))
    db.commit()


def test_the_call_belongs_to_the_run_and_the_person(
    api: TestClient, manager: Headers, run: Json, runs: Runs, db: DbSession, sarvam: FakeSarvam
) -> None:
    [waiting] = runs.people(run["id"])
    assert (waiting["state"], waiting["can_call"]) == (None, True)
    started = call(api, run, manager)
    assert started.status_code == 201, started.text
    [saved] = saved_calls(db)
    assert (str(saved.run_id), str(saved.contact_id)) == (run["id"], waiting["id"])
    assert (saved.attempt, saved.direction) == (1, Direction.OUTBOUND)
    with api.websocket_connect(ticket_url(api, saved.id, manager)) as socket:
        socket.receive_json()
        [talking] = runs.people(run["id"])
        assert (talking["state"], talking["can_call"]) == ("in_progress", False)
        assert talking["call_id"] == str(saved.id)
    spec = PlaybookSpec.model_validate(saved.playbook_spec)
    first = sarvam.received[0]
    assert first["initial_bot_message"] == spoken_opening(spec, "We are closed on Sunday")
    assert "Sunday" not in str(first["agent_variables"])


def test_someone_reached_is_not_called_again(
    api: TestClient, owner: Headers, run: Json, runs: Runs, db: DbSession
) -> None:
    call(api, run, owner)
    for state in (CallState.PROCESSING, CallState.COMPLETED, CallState.ENDED_EARLY):
        end(db, state)
        assert call(api, run, owner).status_code == 409
        assert runs.people(run["id"])[0]["can_call"] is False
    assert runs.get(run["id"])["state"] == "finished"


def test_someone_not_reached_is_tried_once_more_and_never_again(
    api: TestClient, owner: Headers, run: Json, runs: Runs, db: DbSession
) -> None:
    for _ in range(2):
        assert runs.people(run["id"])[0]["can_call"] is True
        assert call(api, run, owner).status_code == 201
        end(db, CallState.NOT_REACHED)
    assert runs.people(run["id"])[0]["can_call"] is False
    assert "twice" in call(api, run, owner).json()["error"]["message"]
    assert [each.attempt for each in saved_calls(db)] == [1, 2]
    assert counts(runs.get(run["id"])) == {"not_reached": 1}


def test_a_call_that_never_connected_is_no_attempt(
    api: TestClient, owner: Headers, run: Json, runs: Runs, db: DbSession
) -> None:
    call(api, run, owner)
    db.execute(update(Call).values(state=CallState.CANCELLED))
    db.commit()
    assert counts(runs.get(run["id"])) == {None: 1}
    assert call(api, run, owner).status_code == 201
    assert [each.attempt for each in saved_calls(db)] == [1, 1]


def test_two_testers_cannot_call_one_person_at_once(
    api: TestClient, owner: Headers, manager: Headers, run: Json, db: DbSession
) -> None:
    with ThreadPoolExecutor() as pool:
        answers = pool.map(lambda who: call(api, run, who).status_code, [owner, manager])
        assert sorted(answers) == [201, 409]
    assert len(saved_calls(db)) == 1


def test_withdrawn_consent_and_suppression_hold_here_too(
    api: TestClient, owner: Headers, run: Json, runs: Runs, db: DbSession
) -> None:
    db.execute(update(Consent).values(withdrawn_at=func.now()))
    db.commit()
    assert "agreed" in call(api, run, owner).json()["error"]["message"]
    [person] = runs.people(run["id"])
    assert person["can_call"] is False
    api.post(f"/api/v1/contacts/{person['id']}/suppress", headers=owner)
    assert "asked not" in call(api, run, owner).json()["error"]["message"]
    assert saved_calls(db) == []


def test_a_stopped_run_calls_nobody(
    api: TestClient, owner: Headers, run: Json, runs: Runs, db: DbSession
) -> None:
    started = call(api, run, owner)
    url = ticket_url(api, saved_calls(db)[0].id, owner)
    assert started.status_code == 201
    runs.stop(run["id"])
    assert call(api, run, owner).status_code == 409
    [stopped] = saved_calls(db)
    assert (stopped.state, stopped.nonce_hash) == (CallState.CANCELLED, None)
    with pytest.raises(WebSocketDenialResponse), api.websocket_connect(url):
        pass
    # They were never called, so another run may.
    assert runs.preview()["eligible"]["count"] == 1


def test_the_page_says_why_someone_is_not_called(
    api: TestClient, owner: Headers, runs: Runs, add_person: AddPerson, db: DbSession
) -> None:
    asked, withdrew, waiting = (str(add_person()) for _ in range(3))
    run = runs.launch()["id"]

    def shown() -> dict[str, tuple[str | None, str | None]]:
        return {each["id"]: (each["state"], each["refusal"]) for each in runs.people(run)}

    assert set(shown().values()) == {(None, None)}
    api.post(f"/api/v1/contacts/{asked}/suppress", headers=owner)
    gone = update(Consent).where(Consent.contact_id == withdrew)
    db.execute(gone.values(withdrawn_at=func.now()))
    db.commit()
    before = {asked: ("cancelled", "suppressed"), withdrew: ("cancelled", "no_consent")}
    assert shown() == before | {waiting: (None, None)}
    assert (runs.get(run)["state"], counts(runs.get(run))) == ("live", {"cancelled": 2, None: 1})
    runs.stop(run)
    assert shown() == before | {waiting: ("cancelled", "stopped")}
    assert counts(runs.get(run)) == {"cancelled": 3}
    assert saved_calls(db) == []


def test_a_run_ends_although_someone_asked_not_to_be_called(
    api: TestClient, owner: Headers, runs: Runs, add_person: AddPerson, db: DbSession
) -> None:
    add_person()
    asked = add_person()
    run = runs.launch()
    api.post(f"/api/v1/contacts/{asked}/suppress", headers=owner)
    [person] = [each for each in runs.people(run["id"]) if each["can_call"]]
    body = {
        "playbook_id": run["playbook_id"],
        "version": run["playbook_version"],
        "run_person": {"run_id": run["id"], "contact_id": person["id"]},
    }
    assert api.post(CALLS, json=body, headers=owner).status_code == 201
    end(db, CallState.COMPLETED)
    assert runs.get(run["id"])["state"] == "finished"
    [called] = [each for each in runs.people(run["id"]) if each["id"] == person["id"]]
    assert (called["state"], called["refusal"]) == ("completed", None)


def test_a_waiting_person_is_in_no_second_run(runs: Runs, run: Json) -> None:
    assert run["state"] == "live"
    assert [each["reason"] for each in runs.preview()["excluded"]] == ["in_open_run"]


def test_only_the_run_decides_whom_and_what(
    api: TestClient, owner: Headers, run: Json, add_person: AddPerson, db: DbSession
) -> None:
    stranger = {"run_id": run["id"], "contact_id": str(add_person())}
    assert call(api, run, owner, run_person=stranger).status_code == 404
    path = f"/api/v1/playbooks/{run['playbook_id']}"
    spec = api.get(path, headers=owner).json()["versions"][0]["spec"]
    edit = {"version": 1, "revision": 1, "spec": spec | {"goal": "Something new"}}
    assert api.put(f"{path}/draft", json=edit, headers=owner).status_code == 200
    assert call(api, run, owner, version=2).status_code == 404
    assert saved_calls(db) == []


def test_a_run_by_phone_has_no_browser_calls(
    api: TestClient,
    app: FastAPI,
    owner: Headers,
    runs: Runs,
    add_person: AddPerson,
    settings: Settings,
) -> None:
    app.state.settings = settings.model_copy(update={"outbound_number_declared": True})
    add_person()
    by_phone = runs.launch()
    assert runs.people(by_phone["id"])[0]["can_call"] is False
    assert "by phone" in call(api, by_phone, owner).json()["error"]["message"]
