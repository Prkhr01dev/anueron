"""Calling people when several businesses share one deployment and one phone line."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session as DbSession

from app.calls.incoming_reconciler import reconcile_outgoing
from app.calls.models import Call, CallState, RunPerson
from app.contacts.models import Contact
from app.core.config import Settings
from app.core.deps import SessionFactory
from app.core.phone import open_phone, seal_phone
from app.identity.credentials import digest
from app.identity.models import Business
from app.jobs.models import Job
from app.runs.gate import MAX_AT_ONCE
from app.sarvam.agents import VoiceAgents
from tests.api.runs.steps import NOON, AddPerson, Runs, Work, saved_calls
from tests.api.runs.test_outcomes import attempt
from tests.conftest import BUSINESS_ID
from tests.db.world import build_other_business, contact, save
from tests.fake_sarvam import ACCOUNT, INTERACTION, FakeSarvam

WEBHOOK = "/api/v1/webhooks/sarvam/outbound-calls"


def forbid(db: DbSession) -> None:
    changed = update(Business).where(Business.id == BUSINESS_ID)
    db.execute(changed.values(may_reach_people=False))
    db.commit()


def test_without_permission_the_plan_offers_the_browser_only(
    runs: Runs, add_person: AddPerson, db: DbSession
) -> None:
    add_person()
    forbid(db)
    seen = runs.preview()
    assert (seen["can_dial"], "not switched on for your business" in seen["why_not"]) == (
        False,
        True,
    )
    assert runs.launch()["source"] == "browser"
    assert saved_calls(db) == []


def test_permission_taken_back_after_the_launch_stops_the_call(
    runs: Runs, add_person: AddPerson, work: Work, sarvam: FakeSarvam, db: DbSession
) -> None:
    add_person()
    runs.launch()
    forbid(db)
    assert work()
    [call] = saved_calls(db)
    assert (call.state, call.refusal, call.cost_paise) == (CallState.CANCELLED, "not_allowed", 0)
    assert sarvam.requests == []


def test_phones_ringing_for_others_count_for_the_shared_line(
    runs: Runs, add_person: AddPerson, work: Work, sarvam: FakeSarvam, db: DbSession
) -> None:
    add_person()
    runs.launch()
    [mine] = saved_calls(db)
    _, world = build_other_business(db)
    for _ in range(MAX_AT_ONCE):
        person = save(db, contact()).id
        save(db, RunPerson(run_id=world.run, contact_id=person))
        started = NOON.astimezone(UTC)
        ringing = world.run_call(contact_id=person, state=CallState.DIALING, started_at=started)
        save(db, ringing)
    later = datetime.now(UTC) + timedelta(days=1)
    db.execute(update(Job).where(Job.subject_id != mine.id).values(run_after=later))
    db.commit()
    assert work()
    assert db.get_one(Call, mine.id, populate_existing=True).state is CallState.QUEUED
    assert sarvam.requests == []


def test_a_launch_that_passes_the_cap_of_one_business_is_refused(
    api: TestClient, runs: Runs, add_person: AddPerson, settings: Settings
) -> None:
    add_person()
    add_person()
    capped = settings.model_copy(update={"business_spend_cap_paise": 4_499})
    api.app.state.settings = capped  # type: ignore[attr-defined]
    seen = runs.preview()
    assert seen["is_over_cap"] is True
    assert runs.try_launch(seen["seen"]).status_code == 409


def test_a_webhook_works_for_the_business_that_made_the_call(
    api: TestClient, db: DbSession
) -> None:
    """The delivery names only a call. Its own secret still decides."""
    business_id, world = build_other_business(db)
    started = datetime.now(UTC) - timedelta(minutes=2)
    call = world.new_call(state=CallState.DIALING, started_at=started, nonce_hash=digest("right"))
    db.add(call)
    db.commit()

    def deliver(nonce: str) -> int:
        body = {
            "attempt_id": "attempt-1",
            "status": "no_answer",
            "interaction_id": None,
            "duration": None,
            "webhook_config": {"metadata": {"call_id": str(call.id), "nonce": nonce}},
        }
        status: int = api.post(WEBHOOK, json=body).status_code
        return status

    assert deliver("wrong") == 401
    assert deliver("right") == 204
    db.expire_all()
    assert (call.state, call.business_id) == (CallState.NOT_REACHED, business_id)


def test_forgotten_calls_are_settled_in_every_business(
    session_factory: SessionFactory, sarvam: FakeSarvam, settings: Settings, db: DbSession
) -> None:
    _, world = build_other_business(db)
    long_ago = datetime.now(UTC) - timedelta(days=2)
    call = save(db, world.run_call(state=CallState.DIAL_UNKNOWN, started_at=long_ago))
    db.commit()
    agents = VoiceAgents(ACCOUNT, sarvam.transport)
    asyncio.run(reconcile_outgoing(session_factory, agents, settings))
    db.expire_all()
    assert call.state is CallState.NOT_REACHED


@pytest.fixture
def two_calls(
    runs: Runs,
    add_person: AddPerson,
    work: Work,
    sarvam: FakeSarvam,
    settings: Settings,
    db: DbSession,
) -> tuple[Call, Call, str]:
    """Sarvam left ours unanswered. Two minutes later another business dialled the person."""
    add_person()
    runs.launch()
    sarvam.errors = {"/outbounds": 504}
    assert work()
    sarvam.errors = {}
    [mine] = saved_calls(db)
    started = datetime.now(UTC) - timedelta(days=2)
    db.execute(update(Call).values(started_at=started))
    person = db.scalars(select(Contact)).one()
    phone = open_phone(person.phone_encrypted, person.phone_hash, settings)
    _, world = build_other_business(db)
    sealed = seal_phone(phone, settings)
    same = contact(
        phone_encrypted=sealed.encrypted, phone_hash=sealed.hash, phone_last4=sealed.last4
    )
    save(db, same)
    save(db, RunPerson(run_id=world.run, contact_id=same.id))
    later = started + timedelta(minutes=2)
    theirs = world.run_call(contact_id=same.id, state=CallState.DIALING, started_at=later)
    save(db, theirs)
    db.commit()
    sarvam.attempts = [attempt(later, user_contact=phone, attempt_id="attempt-b")]
    return db.get_one(Call, mine.id), theirs, phone


@pytest.mark.parametrize("is_saved", [False, True])
def test_a_conversation_of_another_business_is_never_taken(
    two_calls: tuple[Call, Call, str],
    is_saved: bool,
    session_factory: SessionFactory,
    sarvam: FakeSarvam,
    settings: Settings,
    db: DbSession,
) -> None:
    mine, theirs, _ = two_calls
    theirs.provider_attempt_id = "attempt-b"
    if is_saved:
        theirs.state, theirs.interaction_id = CallState.PROCESSING, INTERACTION
        theirs.ended_at = theirs.started_at
    db.commit()
    agents = VoiceAgents(ACCOUNT, sarvam.transport)
    asyncio.run(reconcile_outgoing(session_factory, agents, settings))
    db.expire_all()
    assert (mine.state, mine.interaction_id) == (CallState.NOT_REACHED, None)
    assert (theirs.state, theirs.interaction_id) == (CallState.PROCESSING, INTERACTION)


def test_an_attempt_that_fits_two_businesses_is_given_to_none(
    two_calls: tuple[Call, Call, str],
    session_factory: SessionFactory,
    sarvam: FakeSarvam,
    settings: Settings,
    db: DbSession,
) -> None:
    agents = VoiceAgents(ACCOUNT, sarvam.transport)
    asyncio.run(reconcile_outgoing(session_factory, agents, settings))
    db.expire_all()
    # One of them did talk, so neither is written off as never reached.
    seen = [(call.state, call.interaction_id) for call in two_calls[:2]]
    assert seen == [(CallState.ENDED_EARLY, None)] * 2
