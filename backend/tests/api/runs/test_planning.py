"""Choosing people, seeing who is left out, and launching exactly that."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session as DbSession

from app.calls.models import CallState, RunPerson
from app.contacts.models import Consent, ContactKind
from app.core.config import Settings
from app.core.ids import new_id
from app.jobs.models import Job
from tests.api.conftest import Audit, Headers
from tests.api.runs.steps import EVERYONE, RUNS, AddPerson, Json, Runs, counts, saved_calls


def test_the_plan_shows_who_is_called_and_why_others_are_not(
    runs: Runs, add_person: AddPerson
) -> None:
    busy = add_person("Busy")
    runs.launch({"contact_ids": [str(busy)]})
    asha = add_person("Asha")
    add_person("Never asked", agreed=False)
    add_person("Said no", suppressed=True)
    # Two reasons apply, and only the first counts.
    add_person("Said no before", agreed=False, suppressed=True)
    plan = runs.preview(message="We are closed on Sunday")
    assert plan["eligible"]["count"] == 1
    [person] = plan["eligible"]["items"]
    assert person == {"id": str(asha), "name": "Asha", "kind": "shop", "phone_last4": "0001"}
    assert {each["reason"]: each["count"] for each in plan["excluded"]} == {
        "suppressed": 2,
        "no_consent": 1,
        "in_open_run": 1,
    }
    assert plan["excluded"][0]["items"][0]["name"] == "Said no"
    assert plan["highest_cost_paise"] == 2250
    assert (plan["playbook_version"], plan["can_dial"], plan["why_not"]) == (1, True, None)
    assert "We are closed on Sunday" in plan["spoken_opening"]


def test_withdrawn_consent_is_no_consent(runs: Runs, add_person: AddPerson, db: DbSession) -> None:
    add_person()
    db.execute(update(Consent).values(withdrawn_at=Consent.granted_at))
    db.commit()
    assert [each["reason"] for each in runs.preview()["excluded"]] == ["no_consent"]


def test_a_filter_chooses_the_people_the_contacts_page_shows(
    runs: Runs, add_person: AddPerson, api: TestClient, owner: Headers
) -> None:
    add_person("Asha Stores", kind=ContactKind.DEALER)
    add_person("Asha Medical")
    add_person("Other", kind=ContactKind.DEALER)
    for query in ({"q": "asha"}, {"kind": "dealer"}, {"q": "asha", "kind": "dealer"}, {"q": "%"}):
        listed = api.get("/api/v1/contacts", params=query, headers=owner).json()["items"]
        planned = runs.preview(query)["eligible"]["items"]
        assert {each["id"] for each in planned} == {each["id"] for each in listed}


@pytest.mark.parametrize(
    "audience",
    [
        {},
        {"everyone": False},
        {"everyone": True, "q": "asha"},
        {"kind": "shop", "contact_ids": [str(new_id())]},
        {"contact_ids": [str(new_id())] * 501},
        {"q": ""},
    ],
)
def test_an_unclear_audience_is_refused(
    runs: Runs, api: TestClient, owner: Headers, audience: Json
) -> None:
    response = api.post(f"{RUNS}/preview", json=runs.plan(audience), headers=owner)
    assert response.status_code == 422


def test_an_unknown_contact_is_not_ignored(
    runs: Runs, add_person: AddPerson, api: TestClient, owner: Headers
) -> None:
    chosen = {"contact_ids": [str(add_person()), str(new_id())]}
    response = api.post(f"{RUNS}/preview", json=runs.plan(chosen), headers=owner)
    assert response.status_code == 404


def test_only_a_published_playbook_for_calls_we_make_can_run(
    runs: Runs, api: TestClient, owner: Headers, spec: Json, playbook: Json
) -> None:
    draft = api.post("/api/v1/playbooks", json=spec, headers=owner).json()["id"]
    body = spec | {"key": "answers", "direction": "inbound"}
    inbound = api.post("/api/v1/playbooks", json=body, headers=owner).json()["id"]
    seen = {"version": 1, "revision": 1}
    api.post(f"/api/v1/playbooks/{inbound}/publish", json=seen, headers=owner)
    for playbook_id, status in ((draft, 409), (inbound, 409), (str(new_id()), 404)):
        plan = {"playbook_id": playbook_id, "audience": EVERYONE}
        assert api.post(f"{RUNS}/preview", json=plan, headers=owner).status_code == status


@pytest.mark.parametrize(
    "message",
    [
        "x" * 301,
        "one\ntwo",
        "Hello {{goal}}",
        "See evil.example",
        "Call 98765 43210",
        "",
        "hidden\u202etext",
    ],
)
def test_a_message_is_one_short_plain_line(
    runs: Runs, api: TestClient, owner: Headers, message: str
) -> None:
    response = api.post(f"{RUNS}/preview", json=runs.plan(EVERYONE, message), headers=owner)
    assert response.status_code == 422


def test_launching_queues_one_call_for_each_person_seen(
    runs: Runs, add_person: AddPerson, db: DbSession, audit: Audit
) -> None:
    people = {add_person(), add_person()}
    add_person(agreed=False)
    run = runs.launch(message="We are closed on Sunday")
    assert (run["state"], run["source"], run["people"]) == ("live", "phone", 2)
    assert (run["message"], counts(run)) == ("We are closed on Sunday", {"queued": 2})
    calls = saved_calls(db)
    assert {call.contact_id for call in calls} == people
    assert {(call.state, call.attempt, call.cost_paise) for call in calls} == {
        (CallState.QUEUED, 1, 2250)
    }
    assert set(db.scalars(select(Job.subject_id))) == {call.id for call in calls}
    [launched] = [detail for action, detail in audit() if action == "run.launched"]
    assert launched == {"people": 2, "source": "phone", "version": 1, "is_not_advertising": True}


def test_what_changed_since_the_plan_is_not_launched(
    runs: Runs, add_person: AddPerson, api: TestClient, owner: Headers, db: DbSession
) -> None:
    first = add_person()
    seen = runs.preview(message="Hello")["seen"]
    assert runs.try_launch(seen, message="Something else").status_code == 409
    second = add_person()
    assert runs.try_launch(seen, message="Hello").status_code == 409
    api.post(f"/api/v1/contacts/{second}/suppress", headers=owner)
    # The same people as before, so this is again what the owner saw.
    assert runs.try_launch(seen, message="Hello").status_code == 201
    assert [call.contact_id for call in saved_calls(db)] == [first]


def test_a_new_playbook_version_must_be_seen_first(
    runs: Runs, add_person: AddPerson, api: TestClient, owner: Headers, playbook: Json
) -> None:
    add_person()
    seen = runs.preview()["seen"]
    path = f"/api/v1/playbooks/{playbook['id']}"
    spec = {key: value for key, value in playbook.items() if key != "id"}
    edit = {"version": 1, "revision": 1, "spec": spec | {"goal": "Something new"}}
    api.put(f"{path}/draft", json=edit, headers=owner)
    api.post(f"{path}/publish", json={"version": 2, "revision": 1}, headers=owner)
    assert runs.try_launch(seen).status_code == 409


def test_a_run_planned_for_the_browser_never_dials(
    runs: Runs, add_person: AddPerson, app: FastAPI, settings: Settings, db: DbSession
) -> None:
    """The switch changed between the plan and the launch, or after it."""
    add_person()
    app.state.settings = settings.model_copy(update={"outbound_number_declared": False})
    plan = runs.preview()
    assert plan["can_dial"] is False
    assert "declared" in plan["why_not"]
    app.state.settings = settings
    assert runs.try_launch(plan["seen"]).status_code == 409
    app.state.settings = settings.model_copy(update={"outbound_number_declared": False})
    run = runs.launch()
    assert (run["source"], run["state"], counts(run)) == ("browser", "live", {None: 1})
    assert saved_calls(db) == []
    assert db.scalars(select(Job)).all() == []


def test_nothing_is_launched_while_all_calls_are_off(
    runs: Runs, add_person: AddPerson, app: FastAPI, settings: Settings, db: DbSession
) -> None:
    """Such a run could call nobody, and would keep its people out of every other run."""
    add_person()
    # The switch changed after the plan, which was already for the browser.
    app.state.settings = settings.model_copy(update={"outbound_number_declared": False})
    plan = runs.preview()
    assert plan["calls_are_off"] is False
    off = {"outbound_number_declared": False, "calls_enabled": False}
    app.state.settings = settings.model_copy(update=off)
    refusal = runs.try_launch(plan["seen"])
    plan = runs.preview()
    assert (plan["calls_are_off"], plan["can_dial"]) == (True, False)
    assert (refusal.status_code, refusal.json()["error"]["message"]) == (409, plan["why_not"])
    assert db.scalars(select(RunPerson)).all() == []


def test_two_launches_at_once_call_each_person_once(
    runs: Runs, add_person: AddPerson, db: DbSession
) -> None:
    people = {add_person() for _ in range(3)}
    seen = runs.preview()["seen"]
    with ThreadPoolExecutor() as pool:
        answers = pool.map(lambda _: runs.try_launch(seen).status_code, range(4))
        assert sorted(answers) == [201, 409, 409, 409]
    calls = saved_calls(db)
    assert len(calls) == 3
    assert {call.contact_id for call in calls} == people


def test_overlapping_runs_at_once_share_nobody(
    runs: Runs, add_person: AddPerson, db: DbSession
) -> None:
    both, one, other = (str(add_person()) for _ in range(3))
    audiences = [{"contact_ids": [both, one]}, {"contact_ids": [both, other]}]
    seen = [runs.preview(audience)["seen"] for audience in audiences]
    with ThreadPoolExecutor() as pool:
        answers = pool.map(
            lambda pair: runs.try_launch(*pair).status_code, zip(seen, audiences, strict=True)
        )
        assert sorted(answers) == [201, 409]
    assert len(db.scalars(select(RunPerson)).all()) == 2


def test_an_empty_or_unconfirmed_run_is_refused(
    runs: Runs, add_person: AddPerson, api: TestClient, owner: Headers
) -> None:
    assert runs.try_launch(runs.preview()["seen"]).status_code == 409
    add_person()
    body = runs.plan(EVERYONE) | {"seen": runs.preview()["seen"]}
    for missing in ({}, {"is_not_advertising": False}):
        assert api.post(RUNS, json=body | missing, headers=owner).status_code == 422


def test_a_run_that_could_pass_the_cap_is_refused(
    runs: Runs, add_person: AddPerson, app: FastAPI, settings: Settings
) -> None:
    chosen = {"contact_ids": [str(add_person()), str(add_person())]}
    app.state.settings = settings.model_copy(update={"spend_cap_paise": 4499})
    plan = runs.preview(chosen)
    assert plan["is_over_cap"] is True
    assert runs.try_launch(plan["seen"], chosen).status_code == 409
    fewer = {"contact_ids": chosen["contact_ids"][:1]}
    runs.launch(fewer)
    # What the first run may cost is already set aside.
    assert runs.preview({"contact_ids": chosen["contact_ids"][1:]})["is_over_cap"] is True


def test_runs_are_listed_newest_first(
    runs: Runs, add_person: AddPerson, api: TestClient, manager: Headers
) -> None:
    ids = [runs.launch({"contact_ids": [str(add_person())]})["id"] for _ in range(3)]
    page = api.get(RUNS, params={"limit": 2}, headers=manager).json()
    assert [run["id"] for run in page["items"]] == [ids[2], ids[1]]
    rest = api.get(RUNS, params={"before": page["next_before"]}, headers=manager).json()
    assert [run["id"] for run in rest["items"]] == [ids[0]]
    assert api.get(f"{RUNS}/{new_id()}", headers=manager).status_code == 404
    assert api.get(f"{RUNS}/{new_id()}/people", headers=manager).status_code == 404


def test_the_people_of_a_run_come_in_pages(
    runs: Runs, add_person: AddPerson, api: TestClient, manager: Headers
) -> None:
    people = {str(add_person()) for _ in range(3)}
    path = f"{RUNS}/{runs.launch()['id']}/people"
    page = api.get(path, params={"limit": 2}, headers=manager).json()
    rest = api.get(path, params={"before": page["next_before"]}, headers=manager).json()
    assert {each["id"] for each in page["items"] + rest["items"]} == people


def test_a_large_audience_is_counted_in_full_and_shown_in_part(
    runs: Runs, add_person: AddPerson
) -> None:
    for _ in range(101):
        add_person()
    eligible = runs.preview()["eligible"]
    assert (eligible["count"], len(eligible["items"])) == (101, 100)
