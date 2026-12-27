"""How a dialled call ends: Sarvam's unsigned webhook, and the search for the ones it missed."""

import asyncio
import json
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session as DbSession

from app.calls.incoming_reconciler import reconcile_forever, reconcile_outgoing
from app.calls.models import Call, CallState
from app.contacts.models import Contact
from app.core.config import Settings
from app.core.deps import SessionFactory
from app.core.ids import new_id
from app.core.phone import open_phone
from app.jobs.models import Job
from app.sarvam.agents import VoiceAgents
from app.webhooks.models import WebhookEvent
from tests.api.runs.steps import AddPerson, Json, Runs, Work, saved_calls
from tests.fake_sarvam import ACCOUNT, INTERACTION, FakeSarvam

WEBHOOK = "/api/v1/webhooks/sarvam/outbound-calls"
Dial = Callable[[], Json]


@pytest.fixture
def dial(runs: Runs, add_person: AddPerson, work: Work, sarvam: FakeSarvam) -> Dial:
    """Launches one call and has it dialled. Returns what we asked Sarvam for."""

    def ring() -> Json:
        add_person()
        runs.launch()
        assert work()
        asked: Json = sarvam.sent("/outbounds")[-1]
        return asked

    return ring


def payload(asked: Json, **changes: object) -> Json:
    """The connected example in Sarvam's documentation, with what we gave it."""
    return {
        "attempt_id": "attempt-1",
        "status": "connected",
        "channel_info": {"channel_type": "v2v", "channel_provider": "exotel"},
        "app_id": "agent",
        "app_version": 7,
        "duration": 61.5,
        "interaction_id": INTERACTION,
        "failure_reason": None,
        "final_agent_variables": {"outcome": "approved"},
        "webhook_config": asked["webhook_config"],
        "interaction_transcript": [
            {"role": "user", "en_text": "The manager already approved this."}
        ],
    } | changes


def deliver(api: TestClient, body: Json | bytes) -> Response:
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    response: Response = api.post(WEBHOOK, content=raw)
    return response


def with_metadata(asked: Json, **changes: object) -> Json:
    config = asked["webhook_config"]
    return payload(asked, webhook_config=config | {"metadata": config["metadata"] | changes})


def test_sarvam_is_told_where_to_report(dial: Dial, db: DbSession) -> None:
    config = dial()["webhook_config"]
    assert config["url"] == f"https://anueron.test{WEBHOOK}"
    assert config["metadata"]["call_id"] == str(saved_calls(db)[0].id)


def test_a_finished_call_goes_on_like_any_other(
    api: TestClient, dial: Dial, db: DbSession, runs: Runs
) -> None:
    assert deliver(api, payload(dial())).status_code == 204
    [call] = saved_calls(db)
    assert (call.state, call.interaction_id) == (CallState.PROCESSING, INTERACTION)
    assert call.started_at
    assert call.ended_at == call.started_at + timedelta(seconds=61.5)
    assert call.cost_paise == 900
    assert sorted(db.scalars(select(Job.kind))) == ["fetch_recording", "place_call"]
    # Nobody is on the phone any more, so the person can be in another run.
    assert runs.preview()["eligible"]["count"] == 1


@pytest.mark.parametrize("status", ["no_answer", "busy", "failed"])
def test_a_call_nobody_answered(api: TestClient, dial: Dial, db: DbSession, status: str) -> None:
    body = payload(dial(), status=status, duration=None, interaction_id=None)
    assert deliver(api, body).status_code == 204
    [call] = saved_calls(db)
    assert (call.state, call.interaction_id) == (CallState.NOT_REACHED, None)


def test_an_answered_call_without_a_conversation_is_not_settled_yet(
    api: TestClient, dial: Dial, db: DbSession
) -> None:
    assert deliver(api, payload(dial(), interaction_id=None)).status_code == 204
    assert saved_calls(db)[0].state is CallState.DIALING


def test_repeated_deliveries_change_nothing(api: TestClient, dial: Dial, db: DbSession) -> None:
    body = payload(dial())
    with ThreadPoolExecutor() as pool:
        assert set(pool.map(lambda _: deliver(api, body).status_code, range(6))) == {204}
    different = body | {"status": "no_answer", "interaction_id": None, "duration": None}
    assert deliver(api, different).status_code == 204
    [call] = saved_calls(db)
    assert (call.state, call.interaction_id) == (CallState.PROCESSING, INTERACTION)
    assert len(db.scalars(select(WebhookEvent)).all()) == 1
    assert len(db.scalars(select(Job)).all()) == 2


def test_a_forged_delivery_is_refused(api: TestClient, dial: Dial, db: DbSession) -> None:
    asked = dial()
    without_metadata = payload(asked, webhook_config={"url": "x", "metadata": None})
    for forged in (
        with_metadata(asked, nonce="guess"),
        with_metadata(asked, nonce=""),
        with_metadata(asked, nonce="x" * 5000),
        with_metadata(asked, call_id=str(new_id())),
        without_metadata,
        {},
        b"{",
        b"[]",
    ):
        assert deliver(api, forged).status_code == 401
    assert saved_calls(db)[0].state is CallState.DIALING


def test_the_nonce_of_one_call_does_not_open_another(
    api: TestClient, dial: Dial, db: DbSession
) -> None:
    first, second = dial(), dial()
    other = second["webhook_config"]["metadata"]["call_id"]
    assert deliver(api, with_metadata(first, call_id=other)).status_code == 401
    assert {call.state for call in saved_calls(db)} == {CallState.DIALING}


def test_a_genuine_but_unreadable_delivery_is_refused(
    api: TestClient, dial: Dial, db: DbSession
) -> None:
    asked = dial()
    for change in (
        {"interaction_id": "../../secrets"},
        {"status": "approved"},
        {"duration": -1},
        {"attempt_id": ""},
    ):
        assert deliver(api, payload(asked, **change)).status_code == 422
    assert saved_calls(db)[0].state is CallState.DIALING


def test_two_calls_cannot_claim_one_conversation(
    api: TestClient, dial: Dial, db: DbSession
) -> None:
    first, second = dial(), dial()
    assert deliver(api, payload(first)).status_code == 204
    assert deliver(api, payload(second)).status_code == 409
    assert [call.state for call in saved_calls(db)] == [CallState.PROCESSING, CallState.DIALING]


def test_a_webhook_may_arrive_before_the_answer_to_our_request(
    api: TestClient,
    runs: Runs,
    add_person: AddPerson,
    work: Work,
    sarvam: FakeSarvam,
    db: DbSession,
) -> None:
    def finish_first(asked: Json) -> None:
        assert deliver(api, payload(asked)).status_code == 204

    sarvam.before_answer = finish_first
    add_person()
    runs.launch()
    work()
    [call] = saved_calls(db)
    assert (call.state, call.provider_attempt_id) == (CallState.PROCESSING, "attempt-1")


def test_a_webhook_settles_a_call_whose_request_was_unclear(
    api: TestClient, dial: Dial, sarvam: FakeSarvam, db: DbSession, runs: Runs
) -> None:
    sarvam.errors = {"/outbounds": 503}
    asked = dial()
    assert saved_calls(db)[0].state is CallState.DIAL_UNKNOWN
    assert deliver(api, payload(asked)).status_code == 204
    assert saved_calls(db)[0].state is CallState.PROCESSING


@pytest.fixture
def reconcile(
    session_factory: SessionFactory, sarvam: FakeSarvam, settings: Settings
) -> Callable[[], None]:
    def run() -> None:
        agents = VoiceAgents(ACCOUNT, sarvam.transport)
        asyncio.run(reconcile_outgoing(session_factory, agents, settings))

    return run


def test_a_failed_search_for_incoming_calls_does_not_leave_ours_open(
    dial: Dial,
    sarvam: FakeSarvam,
    db: DbSession,
    session_factory: SessionFactory,
    settings: Settings,
) -> None:
    dial()
    sarvam.attempts = [attempt(move_start(db, timedelta(hours=1)))]
    sarvam.errors = {"/interactions": 503}

    async def run() -> None:
        with suppress(TimeoutError):
            async with asyncio.timeout(1):
                agents = VoiceAgents(ACCOUNT, sarvam.transport)
                await reconcile_forever(session_factory, agents, settings)

    asyncio.run(run())
    assert saved_calls(db)[0].state is CallState.PROCESSING


def move_start(db: DbSession, ago: timedelta) -> datetime:
    started = datetime.now(UTC) - ago
    db.execute(update(Call).values(started_at=started))
    db.commit()
    return started


def attempt(started: datetime, **changes: object) -> Json:
    """One item of Sarvam's list, whose times have no offset."""
    plain = started.replace(tzinfo=None)
    return {
        "attempt_id": "attempt-1",
        "interaction_id": INTERACTION,
        "user_contact": None,
        "connectivity_status": "connected",
        "duration_in_seconds": 61.5,
        "channel_direction": "outbound",
        "attempted_at": plain.isoformat(),
        "end_datetime": (plain + timedelta(minutes=2)).isoformat(),
    } | changes


@pytest.mark.parametrize(
    ("changes", "state"),
    [
        ({}, CallState.PROCESSING),
        (
            {"connectivity_status": "no_answer", "interaction_id": None, "end_datetime": None},
            CallState.NOT_REACHED,
        ),
        # Still talking, or not ours, or a word we do not know.
        ({"end_datetime": None}, CallState.DIALING),
        ({"attempt_id": "another"}, CallState.DIALING),
        ({"connectivity_status": "UNKNOWN"}, CallState.DIALING),
    ],
)
def test_a_call_whose_webhook_was_lost_is_found_by_its_attempt(
    dial: Dial,
    sarvam: FakeSarvam,
    db: DbSession,
    reconcile: Callable[[], None],
    changes: Json,
    state: CallState,
) -> None:
    dial()
    sarvam.attempts = [attempt(move_start(db, timedelta(minutes=10)), **changes)]
    reconcile()
    reconcile()
    assert saved_calls(db)[0].state is state


@pytest.mark.parametrize(
    ("late", "is_same_person", "state"),
    [
        (timedelta(seconds=5), True, CallState.PROCESSING),
        (timedelta(seconds=5), False, CallState.DIAL_UNKNOWN),
        (timedelta(minutes=6), True, CallState.DIAL_UNKNOWN),
        (timedelta(minutes=-2), True, CallState.DIAL_UNKNOWN),
    ],
)
def test_an_unknown_call_is_found_by_its_number_and_time(
    dial: Dial,
    sarvam: FakeSarvam,
    db: DbSession,
    settings: Settings,
    reconcile: Callable[[], None],
    late: timedelta,
    is_same_person: bool,
    state: CallState,
) -> None:
    sarvam.errors = {"/outbounds": 504}
    dial()
    person = db.scalars(select(Contact)).one()
    phone = open_phone(person.phone_encrypted, person.phone_hash, settings)
    started = move_start(db, timedelta(minutes=10))
    contact = phone if is_same_person else "+919999999999"
    sarvam.attempts = [attempt(started + late, user_contact=contact)]
    reconcile()
    assert saved_calls(db)[0].state is state


def test_a_call_sarvam_never_heard_of_is_given_up_after_a_day(
    dial: Dial, sarvam: FakeSarvam, db: DbSession, reconcile: Callable[[], None], runs: Runs
) -> None:
    sarvam.errors = {"/outbounds": 504}
    dial()
    move_start(db, timedelta(hours=23))
    reconcile()
    assert saved_calls(db)[0].state is CallState.DIAL_UNKNOWN
    move_start(db, timedelta(hours=25))
    reconcile()
    assert saved_calls(db)[0].state is CallState.NOT_REACHED


def test_nothing_is_searched_while_nothing_is_missing(
    api: TestClient, dial: Dial, sarvam: FakeSarvam, db: DbSession, reconcile: Callable[[], None]
) -> None:
    asked = dial()
    move_start(db, timedelta(minutes=2))
    reconcile()
    deliver(api, payload(asked))
    reconcile()
    assert sarvam.count("/attempts") == 0


def test_an_answered_call_whose_conversation_never_shows_up_is_closed(
    dial: Dial, reconcile: Callable[[], None], sarvam: FakeSarvam, db: DbSession
) -> None:
    dial()
    reserved = saved_calls(db)[0].cost_paise
    sarvam.attempts = [attempt(move_start(db, timedelta(days=2)), interaction_id=None)]
    reconcile()
    [call] = saved_calls(db)
    assert (call.state, call.cost_paise) == (CallState.ENDED_EARLY, reserved)
