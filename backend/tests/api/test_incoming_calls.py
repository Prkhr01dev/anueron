"""Calls people make to us: the opening, the signed webhook, and the ones it missed."""

import asyncio
import json
import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from pydantic import SecretStr
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session as DbSession

from app.calls import incoming_reconciler
from app.calls.incoming import FinishedCall, record_call
from app.calls.incoming_reconciler import reconcile_calls, reconcile_forever
from app.calls.jobs import call_jobs
from app.calls.messages import MAX_VARIABLE, agent_variables
from app.calls.models import Call, CallSource, CallState, Direction, PhoneLine
from app.contacts.models import Consent, Contact, ContactKind
from app.core.config import REPO_ROOT, Settings
from app.core.deps import SessionFactory
from app.core.external import ExternalFailure
from app.core.ids import new_id
from app.core.phone import seal_phone
from app.core.prompts import read_prompt
from app.identity.models import Business
from app.jobs.models import Job
from app.jobs.runner import run_next
from app.playbooks.disclosure import spoken_opening
from app.playbooks.files import read_playbooks
from app.playbooks.models import PlaybookVersion
from app.playbooks.spec import PlaybookSpec
from app.sarvam.agents import VoiceAgents
from app.sarvam.speech import SpeechToText
from app.webhooks.models import WebhookEvent
from app.webhooks.signature import signature
from tests.api.conftest import VOICE_TOKEN, Audit, Headers
from tests.conftest import BUSINESS_ID
from tests.db.world import contact, long_catalogue, new_call, product, save, user
from tests.fake_sarvam import ACCOUNT, INTERACTION, FakeSarvam, stereo, word

Json = dict[str, Any]
Publish = Callable[..., Json]

START = "/api/v1/voice/on-start"
LINES = "/api/v1/phone-lines"
WEBHOOK = "/api/v1/webhooks/sarvam/calls"
AGENT = {"Authorization": f"Bearer {VOICE_TOKEN}"}
SECRET = SecretStr("webhook-secret-for-tests-only")
OUR_NUMBER, OTHER_NUMBER, CALLER = "+919000000001", "+919000000002", "+919000000003"
MANAGER = "+919000000004"
LONG_AGO = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"sarvam_webhook_secret": SECRET})


@pytest.fixture
def publish(api: TestClient, owner: Headers, spec: Json, db: DbSession) -> Publish:
    """Creates and publishes a playbook that answers calls, as if long ago."""

    def create(key: str = "visit", **changes: object) -> Json:
        body = spec | {"key": key, "direction": "inbound"} | changes
        created = api.post("/api/v1/playbooks", json=body, headers=owner).json()
        path = f"/api/v1/playbooks/{created['id']}/publish"
        seen = {"version": 1, "revision": 1}
        assert api.post(path, json=seen, headers=owner).status_code == 200
        backdate(db, UUID(created["id"]))
        return body | {"id": created["id"]}

    return create


@pytest.fixture
def playbook(publish: Publish, api: TestClient, owner: Headers) -> Json:
    """Published, and answering our number."""
    published = publish()
    assert assign(api, owner, OUR_NUMBER, published).status_code == 204
    return published


def backdate(db: DbSession, playbook_id: UUID) -> None:
    """Published versions never change, so the test steps around the trigger."""
    db.connection().exec_driver_sql("SET LOCAL session_replication_role = replica")
    db.execute(
        update(PlaybookVersion)
        .where(PlaybookVersion.playbook_id == playbook_id)
        .values(published_at=LONG_AGO)
    )
    db.commit()


def assign(api: TestClient, owner: Headers, number: str, playbook: Json) -> Response:
    body = {"phone": number, "playbook_id": playbook["id"]}
    response: Response = api.put(LINES, json=body, headers=owner)
    return response


def spoken(playbook: Json) -> PlaybookSpec:
    return PlaybookSpec.model_validate({k: v for k, v in playbook.items() if k != "id"})


def payload(**changes: object) -> Json:
    """The example in Sarvam's documentation, with our numbers."""
    return {
        "app_id": "agent",
        "app_version": 3,
        "deployment_id": "deployment",
        "interaction_id": INTERACTION,
        "user_phone_number": CALLER,
        "agent_phone_number": OUR_NUMBER,
        "duration": 61.5,
        "final_agent_variables": {"outcome": "approved"},
        "start_datetime": "2026-12-25T05:54:00Z",
        "end_datetime": "2026-12-25T05:55:02Z",
        "interaction_transcript": [
            {"role": "user", "en_text": "The manager already approved this.", "indic_text": None}
        ],
        "metadata": None,
    } | changes


def deliver(
    api: TestClient, body: Json | bytes, *, secret: SecretStr = SECRET, age: float = 0
) -> Response:
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    sent_at = str(int(time.time() - age))
    headers = {"Sarvam-Signature": signature(secret, sent_at, raw), "Sarvam-Timestamp": sent_at}
    response: Response = api.post(WEBHOOK, content=raw, headers=headers)
    return response


def count(db: DbSession, table: type[Any]) -> int:
    counted = db.scalar(select(func.count()).select_from(table)) or 0
    db.rollback()
    return counted


def test_the_agent_opens_a_phone_call_as_it_opens_a_browser_call(
    api: TestClient, playbook: Json, db: DbSession
) -> None:
    response = api.post(START, headers=AGENT, json={"agent_phone_number": OUR_NUMBER})
    spec = spoken(playbook)
    assert response.status_code == 200
    assert response.json() == {
        "opening": spoken_opening(spec),
        "business": str(BUSINESS_ID),
        "manager_phone": "",
        **agent_variables(spec),
    }
    # Reading the instructions writes nothing (SECURITY A6).
    assert count(db, Call) == count(db, Contact) == 0


def test_the_agent_hears_what_is_not_in_stock_when_the_call_is_about_products(
    api: TestClient, publish: Publish, owner: Headers, db: DbSession
) -> None:
    desk = read_playbooks(REPO_ROOT / "playbooks")["order-desk.yaml"]
    published = publish(**desk.model_dump(mode="json", by_alias=True))
    assert assign(api, owner, OUR_NUMBER, published).status_code == 204
    save(db, product(name="Wool shawl", unit="piece"))
    db.commit()
    response = api.post(START, headers=AGENT, json={"agent_phone_number": OUR_NUMBER})
    assert (
        "Not in stock now: Wool shawl (only by the piece; price not known)\n"
        in response.json()["goal"]
    )
    db.add_all(long_catalogue())
    db.commit()
    variables = api.post(START, headers=AGENT, json={"agent_phone_number": OUR_NUMBER}).json()
    assert max(map(len, variables.values())) <= MAX_VARIABLE
    assert "\nNot in stock now: Item 000 " in variables["goal"]
    assert "₹100, एक सौ रुपये, by the piece" in variables["goal"]
    assert "so never say that we do not" in variables["goal"]


def test_an_incoming_call_hears_the_products_as_they_are_now(
    api: TestClient, publish: Publish, owner: Headers, db: DbSession
) -> None:
    desk = read_playbooks(REPO_ROOT / "playbooks")["order-desk.yaml"]
    published = publish(**desk.model_dump(mode="json", by_alias=True))
    assert assign(api, owner, OUR_NUMBER, published).status_code == 204

    def told() -> str:
        response = api.post(START, headers=AGENT, json={"agent_phone_number": OUR_NUMBER})
        assert response.status_code == 200
        return str(response.json()["goal"])

    assert "You have no list of what the business sells" in told()
    shawl = save(db, product(name="Wool shawl", unit="piece"))
    db.commit()
    assert "Wool shawl" in told()
    save(db, product(name="Brass lamp", unit="piece"))
    db.delete(shawl)
    db.commit()
    assert "Brass lamp" in told()
    assert "Wool shawl" not in told()


def test_a_list_that_cannot_be_read_is_never_a_yes(
    api: TestClient,
    publish: Publish,
    owner: Headers,
    db: DbSession,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    desk = read_playbooks(REPO_ROOT / "playbooks")["order-desk.yaml"]
    published = publish(**desk.model_dump(mode="json", by_alias=True))
    assert assign(api, owner, OUR_NUMBER, published).status_code == 204
    save(db, product(name="Wool shawl", unit="piece"))
    db.commit()

    async def broken(session: AsyncSession) -> None:
        await session.execute(text("SELECT * FROM no_such_table"))

    monkeypatch.setattr("app.commerce.briefing.repository.catalogue", broken)
    response = api.post(START, headers=AGENT, json={"agent_phone_number": OUR_NUMBER})
    assert response.status_code == 200
    goal = response.json()["goal"]
    assert "You have no list of what the business sells" in goal
    assert "Never say that we have or sell something" in goal
    assert "Wool shawl" not in goal
    assert "catalogue.unreadable" in caplog.text


@pytest.mark.parametrize("prompt", ["voice_agent.v5", "goods.v2", "goods_none.v1"])
def test_no_instruction_lets_the_agent_claim_other_goods(prompt: str) -> None:
    rules = {
        "voice_agent.v5": "sells something only if the job below names it",
        "goods.v2": "Say that we have or sell something only if it stands here",
        "goods_none.v1": "Never say that we have or sell something",
    }
    assert rules[prompt] in read_prompt(prompt).text


def test_the_number_dialled_selects_the_playbook(
    api: TestClient, owner: Headers, playbook: Json, publish: Publish
) -> None:
    other = publish("other", business_name="Another Shop")
    assign(api, owner, OTHER_NUMBER, other)

    def opening(number: str | None) -> Response:
        response: Response = api.post(START, headers=AGENT, json={"agent_phone_number": number})
        return response

    assert opening(OUR_NUMBER).json()["opening"] == spoken_opening(spoken(playbook))
    assert opening("+91 90000-00002").json()["opening"] == spoken_opening(spoken(other))
    assert opening("+919000000009").status_code == 404
    # With two lines, a missing number could mean either.
    assert opening(None).status_code == opening("{{number}}").status_code == 404


def test_a_playbook_for_both_directions_shows_a_caller_the_way_out(
    api: TestClient, owner: Headers, publish: Publish
) -> None:
    """SECURITY C4: they called us, so they hear how to refuse the recording."""
    both = publish("both", direction="both")
    assign(api, owner, OTHER_NUMBER, both)
    body = {"agent_phone_number": OTHER_NUMBER}
    opening = api.post(START, headers=AGENT, json=body).json()["opening"]
    assert opening == spoken_opening(spoken(both), they_called=True)
    assert opening != spoken_opening(spoken(both))
    assert "rather not be recorded" in opening


@pytest.mark.parametrize("body", [{}, {"agent_phone_number": None}, {"agent_phone_number": ""}])
@pytest.mark.usefixtures("playbook")
def test_with_one_line_the_number_is_not_needed(api: TestClient, body: Json) -> None:
    assert api.post(START, headers=AGENT, json=body).status_code == 200


def test_only_an_owner_decides_which_playbook_answers(
    api: TestClient, owner: Headers, playbook: Json, publish: Publish, audit: Audit
) -> None:
    other = publish("other", name="Other")
    assert assign(api, owner, OUR_NUMBER, other).status_code == 204
    listed = api.get(LINES, headers=owner)
    [line] = listed.json()
    assert OUR_NUMBER.removeprefix("+91") not in listed.text
    assert (line["phone_last4"], line["playbook_id"], line["playbook"]) == (
        "0001",
        other["id"],
        "Other",
    )
    assert api.delete(f"{LINES}/{line['id']}", headers=owner).status_code == 204
    assert api.delete(f"{LINES}/{line['id']}", headers=owner).status_code == 404
    assert api.post(START, headers=AGENT, json={}).status_code == 404
    assert [event for event in audit() if event[0].startswith("phone_line")] == [
        ("phone_line.assigned", {"playbook_id": playbook["id"]}),
        ("phone_line.assigned", {"playbook_id": other["id"]}),
        ("phone_line.removed", {}),
    ]


def test_another_playbook_answers_the_same_number(
    api: TestClient, owner: Headers, publish: Publish, playbook: Json, db: DbSession, audit: Audit
) -> None:
    other = publish("orders", name="Orders")
    line = api.get(LINES, headers=owner).json()[0]
    path = f"{LINES}/{line['id']}/playbook"
    assert line["playbook_id"] == playbook["id"]
    assert api.put(path, json={"playbook_id": other["id"]}, headers=owner).status_code == 204
    (changed,) = api.get(LINES, headers=owner).json()
    assert changed == line | {"playbook_id": other["id"], "playbook": "Orders"}
    assert ("phone_line.assigned", {"playbook_id": other["id"]}) in audit()

    unknown = {"playbook_id": str(UUID(int=1))}
    assert api.put(path, json=unknown, headers=owner).status_code == 409
    db.rollback()
    db.execute(update(Business).values(may_reach_people=False))
    db.commit()
    assert api.put(path, json={"playbook_id": playbook["id"]}, headers=owner).status_code == 403


def set_manager(api: TestClient, owner: Headers, phone: str | None) -> Response:
    [line, *_] = api.get(LINES, headers=owner).json()
    response: Response = api.put(
        f"{LINES}/{line['id']}/manager", json={"phone": phone}, headers=owner
    )
    return response


def briefing(api: TestClient) -> Json:
    response = api.post(START, headers=AGENT, json={"agent_phone_number": OUR_NUMBER})
    assert response.status_code == 200
    answer: Json = response.json()
    return answer


@pytest.mark.usefixtures("playbook")
def test_a_caller_who_asks_for_a_person_reaches_the_manager_the_owner_chose(
    api: TestClient, owner: Headers, publish: Publish, db: DbSession, audit: Audit
) -> None:
    assert briefing(api)["manager_phone"] == ""
    assert "Do not use `call_transfer`" in briefing(api)["hand_over_how"]
    assert set_manager(api, owner, "90000 00004").status_code == 204

    told = briefing(api)
    assert told["manager_phone"] == MANAGER
    assert "use `call_transfer` in the same turn" in told["hand_over_how"]
    # The model reads every other variable, and must never see the number (SECURITY M6).
    others = {name: value for name, value in told.items() if name != "manager_phone"}
    assert MANAGER.removeprefix("+91") not in json.dumps(others)

    listed = api.get(LINES, headers=owner)
    assert MANAGER.removeprefix("+91") not in listed.text
    assert listed.json()[0]["manager_phone_last4"] == "0004"
    line = db.scalars(select(PhoneLine)).one()
    assert line.manager_phone_encrypted
    assert MANAGER.encode() not in line.manager_phone_encrypted
    db.rollback()

    # Another playbook on the same number keeps the manager.
    assert assign(api, owner, OUR_NUMBER, publish("other")).status_code == 204
    assert briefing(api)["manager_phone"] == MANAGER
    assert set_manager(api, owner, None).status_code == 204
    assert briefing(api)["manager_phone"] == ""
    changes = [detail for name, detail in audit() if name == "phone_line.manager_changed"]
    assert changes == [{"is_set": True}, {"is_set": False}]


@pytest.mark.usefixtures("playbook")
def test_a_call_is_never_handed_to_another_agent(
    api: TestClient, owner: Headers, publish: Publish
) -> None:
    """Two of them would talk until the credits are gone."""
    other = publish("other")
    assert assign(api, owner, OTHER_NUMBER, other).status_code == 204
    assert set_manager(api, owner, OUR_NUMBER).status_code == 409
    assert set_manager(api, owner, OTHER_NUMBER).status_code == 409
    assert set_manager(api, owner, "12345").status_code == 422
    assert set_manager(api, owner, MANAGER).status_code == 204
    assert assign(api, owner, MANAGER, other).status_code == 409


def test_only_a_published_inbound_playbook_can_answer(
    api: TestClient, owner: Headers, publish: Publish, spec: Json
) -> None:
    draft = api.post("/api/v1/playbooks", json=spec | {"direction": "inbound"}, headers=owner)
    outbound = publish("outbound", direction="outbound")
    assert assign(api, owner, OUR_NUMBER, draft.json()).status_code == 409
    assert assign(api, owner, OUR_NUMBER, outbound).status_code == 409
    assert assign(api, owner, "12345", outbound).status_code == 422


def test_an_unknown_caller_becomes_a_new_contact_without_consent(
    api: TestClient, playbook: Json, db: DbSession, settings: Settings
) -> None:
    assert deliver(api, payload()).status_code == 204
    call, caller = db.scalars(select(Call)).one(), db.scalars(select(Contact)).one()
    assert (call.direction, call.source, call.state) == (
        Direction.INBOUND,
        CallSource.PHONE,
        CallState.PROCESSING,
    )
    assert (call.contact_id, call.interaction_id, call.cost_paise) == (caller.id, INTERACTION, 900)
    assert call.playbook_spec["key"] == playbook["key"]
    assert (caller.kind, caller.name, caller.phone_last4) == (ContactKind.NEW, None, "0003")
    assert caller.phone_hash == seal_phone(CALLER, settings).hash
    assert CALLER.encode() not in caller.phone_encrypted
    assert count(db, Consent) == 0
    assert db.scalars(select(Job.kind)).all() == ["fetch_recording"]


@pytest.mark.usefixtures("playbook")
def test_a_known_caller_keeps_their_record(
    api: TestClient, db: DbSession, settings: Settings
) -> None:
    phone = seal_phone(CALLER, settings)
    known = save(db, contact(phone_hash=phone.hash, phone_encrypted=phone.encrypted, name="Shop"))
    db.commit()
    assert deliver(api, payload()).status_code == 204
    db.expire_all()
    [saved] = db.scalars(select(Contact)).all()
    assert (saved.id, saved.kind, saved.name) == (known.id, ContactKind.SHOP, "Shop")
    assert db.scalars(select(Call.contact_id)).one() == known.id


@pytest.mark.parametrize("number", [None, "", "anonymous", "+91", "\u0967" * 10, "9" * 500])
@pytest.mark.usefixtures("playbook")
def test_a_call_without_a_usable_number_is_still_recorded(
    api: TestClient, db: DbSession, number: str | None
) -> None:
    assert deliver(api, payload(user_phone_number=number)).status_code == 204
    call = db.scalars(select(Call)).one()
    assert (call.state, call.contact_id) == (CallState.PROCESSING, None)
    assert count(db, Contact) == 0


@pytest.mark.usefixtures("playbook")
def test_repeated_deliveries_make_one_call(api: TestClient, db: DbSession) -> None:
    with ThreadPoolExecutor() as pool:
        answers = pool.map(lambda _: deliver(api, payload()).status_code, range(6))
        assert set(answers) == {204}
    assert deliver(api, payload(user_phone_number=OTHER_NUMBER)).status_code == 204
    assert [count(db, table) for table in (Call, Contact, Job, WebhookEvent)] == [1, 1, 1, 1]


@pytest.mark.usefixtures("playbook")
def test_a_forged_altered_or_old_delivery_is_refused(api: TestClient, db: DbSession) -> None:
    assert deliver(api, payload(), secret=SecretStr("guess")).status_code == 401
    assert deliver(api, payload(), age=301).status_code == 401
    assert deliver(api, payload(), age=-310).status_code == 401
    now = str(int(time.time()))
    raw = json.dumps(payload()).encode()
    signed = signature(SECRET, now, raw)
    for headers, body in (
        ({}, raw),
        ({"Sarvam-Signature": signed}, raw),
        ({"Sarvam-Signature": signed, "Sarvam-Timestamp": now}, raw + b" "),
        ({"Sarvam-Signature": signed, "Sarvam-Timestamp": str(int(now) + 1)}, raw),
        ({"Sarvam-Signature": signed.removeprefix("sha256="), "Sarvam-Timestamp": now}, raw),
        ({"Sarvam-Signature": signed, "Sarvam-Timestamp": "9" * 5000}, raw),
        # Even broken JSON says nothing to a stranger.
        ({}, b"{"),
    ):
        assert api.post(WEBHOOK, content=body, headers=headers).status_code == 401
    assert count(db, Call) == 0


def test_the_signature_is_the_one_sarvam_documents() -> None:
    """Worked out apart from our code: `printf '1.{}' | openssl dgst -sha256 -hmac secret`."""
    expected = "1122767b193110cfec322b6f199b599edbf608ed087f2d27afb0b97d99523908"
    assert signature(SecretStr("secret"), "1", b"{}") == f"sha256={expected}"


@pytest.mark.usefixtures("playbook")
def test_without_a_secret_every_delivery_is_refused(api: TestClient, settings: Settings) -> None:
    api.app.state.settings = settings.model_copy(  # type: ignore[attr-defined]
        update={"sarvam_webhook_secret": None}
    )
    assert deliver(api, payload(), secret=SecretStr("")).status_code == 401
    assert deliver(api, payload(), secret=SecretStr("None")).status_code == 401


@pytest.mark.usefixtures("playbook")
def test_an_oversized_delivery_is_refused(api: TestClient, db: DbSession) -> None:
    assert deliver(api, payload(metadata={"x": "y" * 1_000_000})).status_code == 413
    assert count(db, Call) == 0


@pytest.mark.parametrize(
    "body",
    [
        b"{",
        b"[]",
        json.dumps(payload(interaction_id="../../secrets")).encode(),
        json.dumps(payload(interaction_id="20261225/a?b=c")).encode(),
        json.dumps(payload(duration=-1)).encode(),
    ],
)
@pytest.mark.usefixtures("playbook")
def test_a_signed_but_unreadable_delivery_is_refused(
    api: TestClient, db: DbSession, body: bytes
) -> None:
    response = deliver(api, body)
    assert response.status_code == 422
    assert CALLER not in response.text
    assert count(db, Call) == 0


@pytest.mark.usefixtures("playbook")
def test_nothing_personal_is_logged(api: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG):
        deliver(api, payload())
        deliver(api, payload(interaction_id="bad"))
    for private in (CALLER, CALLER[-10:], OUR_NUMBER, "already approved", INTERACTION):
        assert private not in caplog.text


@pytest.mark.usefixtures("playbook")
def test_missing_times_come_from_the_delivery_and_the_duration(
    api: TestClient, db: DbSession
) -> None:
    assert deliver(api, payload(start_datetime=None, end_datetime=None)).status_code == 204
    call = db.scalars(select(Call)).one()
    assert call.started_at
    assert call.ended_at
    assert call.ended_at - call.started_at == timedelta(seconds=61.5)
    assert abs(datetime.now(UTC) - call.ended_at) < timedelta(minutes=1)


@pytest.mark.usefixtures("playbook")
def test_a_long_phone_call_is_charged_in_full(api: TestClient, db: DbSession) -> None:
    """The browser's five-minute limit does not apply to it."""
    deliver(api, payload(end_datetime="2026-12-25T06:06:00Z"))
    assert db.scalars(select(Call.cost_paise)).one() == 12 * 450


def test_a_call_keeps_the_version_that_answered_it(
    api: TestClient, owner: Headers, playbook: Json, db: DbSession
) -> None:
    """Published after the call, so the caller never heard it."""
    path = f"/api/v1/playbooks/{playbook['id']}"
    spec = {key: value for key, value in playbook.items() if key != "id"}
    edit = {"version": 1, "revision": 1, "spec": spec | {"goal": "Something new"}}
    assert api.put(f"{path}/draft", json=edit, headers=owner).status_code == 200
    seen = {"version": 2, "revision": 1}
    assert api.post(f"{path}/publish", json=seen, headers=owner).status_code == 200
    deliver(api, payload())
    assert db.scalars(select(Call.playbook_spec)).one()["goal"] == playbook["goal"]
    assert "Something new" in api.post(START, headers=AGENT, json={}).json()["goal"]


def test_a_call_no_playbook_answers_can_be_sent_again(
    api: TestClient, owner: Headers, playbook: Json, db: DbSession
) -> None:
    to_other = payload(agent_phone_number=OTHER_NUMBER)
    assert deliver(api, to_other).status_code == 404
    assert count(db, Call) == count(db, Contact) == count(db, WebhookEvent) == 0
    assign(api, owner, OTHER_NUMBER, playbook)
    assert deliver(api, to_other).status_code == 204
    assert count(db, Call) == 1


@pytest.mark.usefixtures("playbook")
def test_a_phone_call_takes_the_same_path_as_a_browser_call(
    api: TestClient,
    owner: Headers,
    session_factory: SessionFactory,
    sarvam: FakeSarvam,
    tmp_path: Path,
) -> None:
    sarvam.recording = stereo(2000)
    sarvam.words = {"contact.wav": [word("दस", 0.2, 0.4)], "agent.wav": [word("कितने?", 0, 0.1)]}
    deliver(api, payload())
    kinds = call_jobs(
        session_factory,
        VoiceAgents(ACCOUNT, sarvam.transport),
        SpeechToText(ACCOUNT, "saaras:v4", sarvam.transport),
        tmp_path,
    )
    # Others may add later steps, so only these two are run here.
    for _ in range(2):
        assert asyncio.run(run_next(session_factory, kinds))
    [listed] = api.get("/api/v1/calls", headers=owner).json()["items"]
    call = api.get(f"/api/v1/calls/{listed['id']}", headers=owner).json()
    assert (call["source"], call["state"], call["recording_ms"]) == ("phone", "completed", 2000)
    assert [line["text"] for line in call["transcript"]] == ["कितने?", "दस"]
    # Fetched from Sarvam under the call's own ID, with our key.
    assert sarvam.count(f"/recordings/{INTERACTION}") == 1


def listed(ended_ago: timedelta = timedelta(hours=1), **changes: object) -> Json:
    """One item of Sarvam's list, whose times have no offset."""
    ended = datetime.now(UTC).replace(tzinfo=None) - ended_ago
    return {
        "interaction_id": INTERACTION,
        "user_identifier": CALLER,
        "user_contact": CALLER,
        "bot_contact_identifier": OUR_NUMBER,
        "channel_direction": "inbound",
        "deployment_id": "deployment",
        "start_datetime": (ended - timedelta(seconds=90)).isoformat(),
        "end_datetime": ended.isoformat(),
        "is_debug_call": 0,
        "agent_variables": {"goal": "x"},
    } | changes


@pytest.fixture
def reconcile(
    session_factory: SessionFactory, sarvam: FakeSarvam, settings: Settings
) -> Callable[[], None]:
    def run() -> None:
        agents = VoiceAgents(ACCOUNT, sarvam.transport)
        asyncio.run(reconcile_calls(session_factory, agents, settings))

    return run


@pytest.mark.parametrize(
    ("statuses", "answered"),
    [
        ([], None),
        (["no_answer"], False),
        (["busy", "failed"], False),
        (["no_answer", "connected"], True),
        (["something new"], False),
    ],
)
@pytest.mark.usefixtures("playbook")
def test_a_call_says_whether_the_manager_took_it(
    api: TestClient,
    owner: Headers,
    sarvam: FakeSarvam,
    reconcile: Callable[[], None],
    statuses: list[str],
    answered: bool | None,
) -> None:
    assert deliver(api, payload()).status_code == 204
    phone = {"type": "phone", "value": MANAGER}
    sarvam.interactions = [
        listed(forwarded_calls=[{"status": each, "forwarded_to": phone} for each in statuses])
    ]
    reconcile()
    [call] = api.get("/api/v1/calls", headers=owner).json()["items"]
    assert call["manager_answered"] is answered
    detail = api.get(f"/api/v1/calls/{call['id']}", headers=owner)
    assert detail.json()["manager_answered"] is answered
    assert MANAGER.removeprefix("+91") not in detail.text
    assert sarvam.requests[0].url.params["include_forwarded_calls"] == "true"


@pytest.mark.usefixtures("playbook")
def test_a_call_whose_webhook_was_lost_is_found_once(
    api: TestClient, db: DbSession, sarvam: FakeSarvam, reconcile: Callable[[], None]
) -> None:
    sarvam.interactions = [listed()]
    reconcile()
    reconcile()
    assert deliver(api, payload()).status_code == 204
    call = db.scalars(select(Call)).one()
    assert (call.state, call.cost_paise) == (CallState.PROCESSING, 900)
    assert call.started_at
    age = datetime.now(UTC) - call.started_at
    assert timedelta(minutes=61) < age < timedelta(minutes=63)
    assert [count(db, table) for table in (Contact, Job, WebhookEvent)] == [1, 1, 1]
    sent = sarvam.requests[0].url.params
    assert datetime.fromisoformat(sent["start_datetime"]).utcoffset() == timedelta(0)


@pytest.mark.parametrize(
    "changes",
    [
        {"user_identifier": str(new_id()), "user_contact": None},
        {"deployment_id": None},
        {"channel_direction": "outbound"},
        {"end_datetime": None},
        {"bot_contact_identifier": OTHER_NUMBER},
        {"ended_ago": timedelta(minutes=1)},
    ],
    ids=["browser", "no deployment", "outbound", "live", "not our line", "webhook due"],
)
@pytest.mark.usefixtures("playbook")
def test_other_conversations_are_left_alone(
    db: DbSession, sarvam: FakeSarvam, reconcile: Callable[[], None], changes: Json
) -> None:
    sarvam.interactions = [listed(**changes)]
    reconcile()
    assert count(db, Call) == count(db, Contact) == 0


@pytest.mark.usefixtures("playbook")
def test_a_browser_call_is_never_changed(
    db: DbSession, sarvam: FakeSarvam, reconcile: Callable[[], None]
) -> None:
    version = db.scalars(select(PlaybookVersion)).one()
    tester = save(db, user()).id
    ours = {"source": CallSource.BROWSER, "tester_id": tester, "interaction_id": INTERACTION}
    call_id = save(db, new_call(version.id, state=CallState.IN_PROGRESS, **ours)).id
    db.commit()
    sarvam.interactions = [listed()]
    reconcile()
    db.expire_all()
    call = db.scalars(select(Call)).one()
    assert (call.id, call.state) == (call_id, CallState.IN_PROGRESS)
    assert count(db, Job) == 0


@pytest.mark.usefixtures("playbook")
def test_one_bad_call_does_not_hide_the_others(
    db: DbSession,
    sarvam: FakeSarvam,
    reconcile: Callable[[], None],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad = "20261225/bad"

    async def fail_for_one(session: AsyncSession, settings: Settings, call: FinishedCall) -> object:
        if call.interaction_id == bad:
            raise RuntimeError
        return await record_call(session, settings, call)

    monkeypatch.setattr(incoming_reconciler, "record_call", fail_for_one)
    sarvam.interactions = [listed(interaction_id=bad), listed()]
    reconcile()
    assert db.scalars(select(Call.interaction_id)).all() == [INTERACTION]


@pytest.mark.usefixtures("playbook")
def test_the_search_reads_every_page_but_has_an_end(
    db: DbSession, sarvam: FakeSarvam, reconcile: Callable[[], None]
) -> None:
    unreadable = {"interaction_id": "odd id"}
    sarvam.interactions = [unreadable] * 100 + [listed()]
    reconcile()
    assert (sarvam.count("/interactions"), count(db, Call)) == (2, 1)
    sarvam.interactions = [unreadable] * 5000
    reconcile()
    assert sarvam.count("/interactions") == 2 + 10


def test_a_failed_search_changes_nothing(
    db: DbSession, sarvam: FakeSarvam, reconcile: Callable[[], None]
) -> None:
    sarvam.errors = {"/interactions": 503}
    with pytest.raises(ExternalFailure, match="sarvam_503"):
        reconcile()
    assert count(db, Call) == 0


@pytest.mark.usefixtures("playbook")
def test_the_search_goes_on_after_a_failure(
    db: DbSession,
    sarvam: FakeSarvam,
    session_factory: SessionFactory,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(incoming_reconciler, "INTERVAL_SECONDS", 0.05)
    sarvam.interactions, sarvam.errors = [listed()], {"/interactions": 503}

    async def run() -> None:
        asyncio.get_running_loop().call_later(0.1, sarvam.errors.clear)
        agents = VoiceAgents(ACCOUNT, sarvam.transport)
        with suppress(TimeoutError):
            async with asyncio.timeout(1):
                await reconcile_forever(session_factory, agents, settings)

    asyncio.run(run())
    assert sarvam.count("/interactions") > 2
    assert count(db, Call) == 1
