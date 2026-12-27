"""Deleting a person on request, and everything that is older than we may keep it."""

import asyncio
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.actions.models import Approval, Decision, Proposal, ProposalEdit, ProposalStatus
from app.assistant.models import AssistantMessage
from app.audit.models import AuditEvent
from app.callers.models import Named, SaidName
from app.calls.models import Call, CallSource, CallState, OptOut, Run, RunPerson, Utterance
from app.calls.recording import recording_path
from app.commerce.models import Order
from app.contacts.models import Consent, ConsentPurpose, Contact, ContactKind, Suppression
from app.core.config import REPO_ROOT
from app.core.deps import SessionFactory
from app.core.fields import FieldType
from app.core.tenancy import acting_for, business_in_force
from app.evidence.models import FieldValue, ValueEvidence, ValueStatus
from app.jobs.models import Job, JobStatus
from app.models import Base
from app.notifications.models import Notification, NotificationStatus
from app.playbooks.files import read_playbooks
from app.playbooks.models import Playbook, PlaybookVersion
from app.privacy import purge as purge_module
from app.privacy.erasure import Eraser
from app.privacy.purge import RETENTION, Purged, purge_expired, purge_forever
from app.privacy.repository import REMOVED
from app.quotes.models import DIMENSIONS, IndexedExchange
from app.registry import all_actions
from app.sarvam.models import UsageEvent
from app.webhooks.models import WebhookEvent
from tests.api.conftest import Audit, Headers
from tests.conftest import BUSINESS_ID
from tests.db.world import (
    add_business,
    contact,
    new_approval,
    new_call,
    new_proposal,
    new_utterance,
    new_value,
    save,
    user,
)

NOW = datetime.now(UTC)
OLD = NOW - RETENTION - timedelta(hours=1)
SAID = "Ramesh की दुकान, आवाज़ sentinel"
Json = dict[str, Any]
Erase = Callable[[UUID], int]


class Shop:
    """One person whose call left a trace in every table that can hold one."""

    def __init__(self, db: DbSession, data_dir: Path) -> None:
        self.db, self.data_dir = db, data_dir
        self.owner = save(db, user()).id
        playbook = save(db, Playbook(key="any", name="Any")).id
        self.version = save(db, PlaybookVersion(playbook_id=playbook, version=1, spec={})).id
        self.boss = save(db, contact(kind=ContactKind.OWNER, name="Boss")).id
        self.person = self.new_person()
        self.call = self.new_call(self.person)

    def new_person(self, **changes: object) -> UUID:
        person = save(self.db, contact(name="Ramesh sentinel", **changes))
        for purpose in (ConsentPurpose.AI_CALL, ConsentPurpose.PUBLIC_DEMO):
            consent = Consent(contact_id=person.id, purpose=purpose, method="form", granted_at=OLD)
            save(self.db, consent)
        return person.id

    def new_call(self, person: UUID | None, **changes: object) -> UUID:
        defaults: Json = {
            "contact_id": person,
            "interaction_id": f"20261225/{uuid4()}",
            "started_at": NOW,
            "ended_at": NOW,
            "recording_ms": 9000,
            "cost_paise": 450,
            "opt_out": OptOut.NONE,
        }
        call = save(self.db, new_call(self.version, **defaults | changes)).id
        heard = save(self.db, new_utterance(call, text=SAID)).id
        value = save(self.db, new_value(call, value=SAID))
        save(self.db, ValueEvidence(field_value_id=value.id, utterance_id=heard, call_id=call))
        value.status, value.confirmed_by_utterance_id = ValueStatus.VERIFIED, heard
        exchange = IndexedExchange(
            call_id=call, first_seq=0, last_seq=0, embedding=[0.5] * DIMENSIONS, model="m"
        )
        save(self.db, exchange)
        save(self.db, Job(kind="verify", subject_id=call, status=JobStatus.DONE))
        save(self.db, WebhookEvent(event_key=f"event {call}", call_id=call))
        save(self.db, UsageEvent(call_id=call, model="m", prompt_version="v1", cost_paise=7))
        recording_path(self.data_dir, call).parent.mkdir(exist_ok=True)
        recording_path(self.data_dir, call).write_bytes(b"voice")
        return call

    def request(
        self, action: str, payload: Json, decision: Decision | None = None, **changes: object
    ) -> UUID:
        """Edited once. With a decision, also announced to the owner and to the person."""
        status = ProposalStatus(decision or "ready")
        content: Json = {"original_payload": payload, "payload": payload, "version": 2}
        proposal = save(
            self.db, new_proposal(self.call, status, action=action, warnings=[SAID], **content)
        ).id
        edit = ProposalEdit(
            proposal_id=proposal,
            from_version=1,
            before=payload,
            after=payload,
            edited_by=self.owner,
        )
        save(self.db, edit)
        if decision:
            approved = decision is Decision.APPROVED
            approval = new_approval(
                proposal,
                decision,
                self.owner,
                proposal_version=2,
                original_payload=payload,
                final_payload=payload if approved else None,
                reason=None if approved else SAID,
            )
            save(self.db, approval)
            if approved:
                for recipient in (self.boss, self.person):
                    self.message(approval.id, recipient, **changes)
        return proposal

    def message(self, approval: UUID, recipient: UUID, **changes: object) -> None:
        defaults: Json = {
            "approval_id": approval,
            "recipient_id": recipient,
            "template": "confirmed",
            "language": "hi-IN",
            "parameters": ["Test", SAID],
            "body": SAID,
            "status": NotificationStatus.PREVIEW,
        }
        message = save(self.db, Notification(**defaults | changes))
        save(self.db, Job(kind="send_whatsapp", subject_id=message.id, status=JobStatus.DONE))

    def launched(self) -> Json:
        """What a phone call in a run with this person needs."""
        run = Run(playbook_version_id=self.version, launched_by=self.owner, source=CallSource.PHONE)
        run_id = save(self.db, run).id
        save(self.db, RunPerson(run_id=run_id, contact_id=self.person))
        return {"direction": "outbound", "run_id": run_id, "attempt": 1}

    def chat(self, **changes: object) -> UUID:
        defaults: Json = {
            "user_id": self.owner,
            "chat_id": self.owner,
            "text": "Hello",
            "reply": "Hello",
            "outline": "Hello",
            "cards": [],
            "suggestions": [],
            "phones_encrypted": [],
            "phones_hash": [],
            "prompt_version": "v1",
        }
        return save(self.db, AssistantMessage(**defaults | changes)).id

    def count(self, table: type[Base]) -> int:
        return len(self.db.execute(select(table)).all())


@pytest.fixture
def shop(db: DbSession, tmp_path: Path) -> Shop:
    return Shop(db, tmp_path)


def path(person: UUID) -> str:
    return f"/api/v1/contacts/{person}/erasure"


@pytest.fixture
def erase(api: TestClient, owner: Headers, db: DbSession) -> Erase:
    """Previews, then confirms what was shown."""

    def run(person: UUID) -> int:
        db.commit()
        shown = api.get(path(person), headers=owner)
        assert shown.status_code == 200, shown.text
        done = api.post(path(person), headers=owner, json={"seen": shown.json()["seen"]})
        db.expire_all()
        return int(done.status_code)

    return run


def everything(db: DbSession) -> str:
    """Every row of every table, as text."""
    return "\n".join(
        str(row)
        for table in Base.metadata.sorted_tables
        for row in db.execute(select(func.to_jsonb(text(f'"{table.name}".*'))).select_from(table))
    )


def test_nothing_that_was_said_or_known_is_left(db: DbSession, shop: Shop, erase: Erase) -> None:
    person = db.get_one(Contact, shop.person)
    phone_hash = person.phone_hash
    save(db, Suppression(phone_hash=phone_hash, method="call"))
    shop.request("log_feedback", {"comment": SAID}, Decision.APPROVED)
    shop.request("unknown_action", {"comment": SAID}, Decision.DECLINED)
    shop.request("open", {"comment": SAID})
    db.commit()
    assert "sentinel" in everything(db)

    assert erase(shop.person) == 204

    assert "sentinel" not in everything(db)
    assert db.get(Contact, shop.person) is None
    for table in (Utterance, FieldValue, ValueEvidence, IndexedExchange, WebhookEvent, Consent):
        assert shop.count(table) == 0, table
    assert not recording_path(shop.data_dir, shop.call).exists()
    assert [row.phone_hash for row in db.scalars(select(Suppression))] == [phone_hash]


def test_decisions_and_orders_stay_without_the_person(
    db: DbSession, shop: Shop, erase: Erase
) -> None:
    items: Json = {"items": [{"product_id": str(uuid4()), "quantity": 12}]}
    ordered = shop.request("create_order", items, Decision.APPROVED)
    refused = shop.request("request_callback", {"callback_on": "2026-12-30"}, Decision.DECLINED)
    waiting = shop.request("adjust_stock", items)
    approval = db.scalars(select(Approval).where(Approval.proposal_id == ordered)).one()
    save(db, Order(approval_id=approval.id))

    assert erase(shop.person) == 204

    assert shop.count(Order) == 1
    decisions = {each.proposal_id: each for each in db.scalars(select(Approval))}
    assert decisions.keys() == {ordered, refused}
    kept = decisions[ordered]
    assert (kept.original_payload, kept.final_payload) == (items, items)
    assert (kept.decided_by, kept.decision) == (shop.owner, Decision.APPROVED)
    assert decisions[refused].original_payload == {"callback_on": "2026-12-30"}
    assert decisions[refused].reason == REMOVED
    assert db.get(Proposal, waiting) is None
    edits = {edit.proposal_id: edit.after for edit in db.scalars(select(ProposalEdit))}
    assert edits == {ordered: items, refused: {"callback_on": "2026-12-30"}}
    # The owner's copy names products only. The person's own copy is gone.
    assert [each.recipient_id for each in db.scalars(select(Notification))] == [shop.boss]


@pytest.mark.parametrize("decision", [Decision.APPROVED, Decision.DECLINED])
def test_an_address_goes_and_the_order_stays(
    db: DbSession, shop: Shop, erase: Erase, decision: Decision
) -> None:
    items: Json = {"items": [{"product_id": str(uuid4()), "quantity": 12}]}
    shop.request("create_order", items | {"address": "House 12, Neem Lane"}, decision)
    db.commit()
    assert "Neem" in everything(db)
    assert erase(shop.person) == 204
    assert "Neem" not in everything(db)
    [kept] = db.scalars(select(Approval))
    assert kept.original_payload == items
    assert kept.final_payload == (items if decision is Decision.APPROVED else None)
    [edit] = db.scalars(select(ProposalEdit))
    assert (edit.before, edit.after) == (items, items)


def test_chats_that_repeat_an_address_go_too(db: DbSession, shop: Shop, erase: Erase) -> None:
    asked = {"key": "deliver_to", "type": "address", "ask": "Where?"}
    spec = FEEDBACK.model_dump(mode="json", by_alias=True)
    call = shop.new_call(shop.person, playbook_spec=spec | {"fields": [*spec["fields"], asked]})
    save(db, new_value(call, field_key="deliver_to", value="House 12, Neem Lane"))
    shop.chat(reply="It goes to House 12, Neem Lane.")
    assert erase(shop.person) == 204
    assert shop.count(AssistantMessage) == 0


def test_the_call_still_counts_and_cannot_come_back(
    db: DbSession, shop: Shop, erase: Erase
) -> None:
    call = db.get_one(Call, shop.call)
    interaction = call.interaction_id
    assert erase(shop.person) == 204
    db.refresh(call)
    assert (call.contact_id, call.recording_ms, call.erased_at is None) == (None, None, False)
    assert (call.cost_paise, call.state) == (450, CallState.COMPLETED)
    assert shop.count(UsageEvent) == 1
    # Without it, the reconciler would read the call from Sarvam's list and save it again.
    assert call.interaction_id == interaction


def test_a_browser_call_does_not_become_public(db: DbSession, shop: Shop, erase: Erase) -> None:
    """Without its contact it would look like one of our own tests."""
    call = shop.new_call(
        shop.person, source=CallSource.BROWSER, tester_id=shop.owner, is_public_demo=True
    )
    assert erase(shop.person) == 204
    assert not db.get_one(Call, call).is_public_demo


def test_a_call_that_can_no_longer_be_read_is_closed(
    db: DbSession, shop: Shop, erase: Erase
) -> None:
    outbound = shop.launched()
    queued = shop.new_call(shop.person, state=CallState.QUEUED, **outbound)
    unread = shop.new_call(shop.person, state=CallState.PROCESSING, **outbound | {"attempt": 2})
    save(db, Job(kind="transcribe", subject_id=unread))
    assert erase(shop.person) == 204
    assert db.get_one(Call, queued).state is CallState.CANCELLED
    assert db.get_one(Call, queued).cost_paise == 0
    assert db.get_one(Call, unread).state is CallState.ENDED_EARLY
    assert db.scalars(select(Job).where(Job.subject_id == unread)).all() == []


def test_chats_that_name_the_person_go_too(db: DbSession, shop: Shop, erase: Erase) -> None:
    person = db.get_one(Contact, shop.person)
    shop.chat(text="Call RAMESH Sentinel")
    shop.chat(cards=[{"type": "stop_contacting", "contact_ids": [str(person.id)]}])
    shop.chat(phones_hash=[person.phone_hash], phones_encrypted=[b"sealed"])
    other = shop.chat()
    assert erase(shop.person) == 204
    assert db.scalars(select(AssistantMessage.id)).all() == [other]


def test_chats_that_show_a_nameless_person_by_their_number_go_too(
    db: DbSession, shop: Shop, erase: Erase
) -> None:
    """The assistant tells of a call with someone unnamed as "Number ending 1234"."""
    person = db.get_one(Contact, shop.person)
    person.name = None
    db.commit()
    shop.chat(reply=f"Number ending {person.phone_last4}, 26 Dec, 11:20: 10 pieces")
    other = shop.chat(reply="Number ending 4321, 26 Dec, 11:20: 10 pieces")
    assert person.phone_last4 != "4321"
    assert erase(shop.person) == 204
    assert db.scalars(select(AssistantMessage.id)).all() == [other]


def test_chats_with_the_name_that_a_caller_gave_go_too(
    db: DbSession, shop: Shop, erase: Erase
) -> None:
    call = shop.new_call(shop.person)
    line = save(db, new_utterance(call, seq=1, text="मैं रमेश"))
    save(db, SaidName(call_id=call, kind=Named.PERSON, utterance_id=line.id, name="रमेश"))
    db.commit()
    shop.chat(reply="रमेश, 26 Dec, 11:20: 10 pieces")
    other = shop.chat()
    assert erase(shop.person) == 204
    assert db.scalars(select(AssistantMessage.id)).all() == [other]
    assert not db.scalars(select(SaidName)).all()


WITH_NUMBER = "ask my brother at 9876543210 behind the temple"
[FEEDBACK] = [
    each
    for each in read_playbooks(REPO_ROOT / "playbooks").values()
    if each.key == "product-feedback"
]
COMMENT = next(field.key for field in FEEDBACK.fields if field.type is FieldType.TEXT)
CHOICE = next(field.key for field in FEEDBACK.fields if field.type is FieldType.CHOICE)


def test_chats_that_repeat_what_the_person_said_go_too(
    db: DbSession, shop: Shop, erase: Erase
) -> None:
    call = shop.new_call(shop.person, playbook_spec=FEEDBACK.model_dump(mode="json", by_alias=True))
    said = "The smell was far too strong for my mother. " * 8
    save(db, new_value(call, field_key=COMMENT, value=said))
    save(db, new_value(call, field_key=COMMENT, item_index=1, value=WITH_NUMBER))
    save(db, new_value(call, field_key=CHOICE, value="Much too strong"))
    shop.chat(reply=f"One comment:\n- “{said[:199]}")
    shop.chat(reply="- “ask my brother at [P1] behind the temple”")
    shop.chat(cards=[{"type": "open", "call_id": str(call)}])
    # A choice is no one's own words, so what many people chose stays.
    others = [shop.chat(reply="Much too strong: 14, Good: 2"), shop.chat(reply="5 calls")]
    assert erase(shop.person) == 204
    assert set(db.scalars(select(AssistantMessage.id))) == set(others)


def test_a_playbook_that_todays_rules_refuse_does_not_stop_a_deletion(
    db: DbSession, shop: Shop, erase: Erase
) -> None:
    spec = FEEDBACK.model_dump(mode="json", by_alias=True) | {"languages": [], "of_old": True}
    with pytest.raises(ValidationError):
        type(FEEDBACK).model_validate(spec)
    call = shop.new_call(shop.person, playbook_spec=spec)
    save(db, new_value(call, field_key=COMMENT, value=SAID))
    shop.chat(reply=f"One comment: “{SAID}”")
    assert erase(shop.person) == 204
    assert not db.scalars(select(AssistantMessage.id)).all()


def test_the_preview_counts_what_goes_and_what_stays(
    api: TestClient, owner: Headers, db: DbSession, shop: Shop
) -> None:
    shop.request("log_feedback", {"comment": SAID}, Decision.APPROVED)
    shop.request("open", {"comment": SAID})
    shop.new_call(shop.boss)
    db.commit()
    shown = api.get(path(shop.person), headers=owner).json()
    assert len(shown.pop("seen")) == 64
    assert shown == {
        "calls": 1,
        "recordings": 1,
        "transcript_lines": 1,
        "values": 1,
        "messages": 1,
        "chat_messages": 0,
        "open_requests": 1,
        "decisions_kept": 1,
        "orders_kept": 0,
        "stays_blocked": False,
        "copies_at_sarvam": 1,
    }


def test_only_what_was_shown_is_deleted(
    api: TestClient, owner: Headers, db: DbSession, shop: Shop
) -> None:
    db.commit()
    seen = api.get(path(shop.person), headers=owner).json()["seen"]
    shop.new_call(shop.person)
    db.commit()
    refused = api.post(path(shop.person), headers=owner, json={"seen": seen})
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "stale_version")
    assert shop.count(Utterance) == 2


def _live(shop: Shop) -> None:
    shop.new_call(shop.person, state=CallState.IN_PROGRESS)


def _maybe_ringing(shop: Shop) -> None:
    shop.new_call(shop.person, state=CallState.DIAL_UNKNOWN, **shop.launched())


def _transcribing(shop: Shop) -> None:
    job = Job(kind="transcribe", subject_id=shop.call, status=JobStatus.RUNNING)
    # Not from NOW: a slow run of all tests takes longer than this lease.
    job.leased_until = datetime.now(UTC) + timedelta(minutes=5)
    save(shop.db, job)


def _sending(shop: Shop) -> None:
    items: Json = {"items": []}
    shop.request("create_order", items, Decision.APPROVED, status=NotificationStatus.SENDING)


@pytest.mark.parametrize("begin", [_live, _maybe_ringing, _transcribing, _sending])
def test_nothing_is_deleted_under_running_work(
    db: DbSession, shop: Shop, erase: Erase, begin: Callable[[Shop], None]
) -> None:
    """Its result would be saved after the deletion."""
    begin(shop)
    assert erase(shop.person) == 409
    assert db.get(Contact, shop.person) is not None
    assert recording_path(shop.data_dir, shop.call).exists()


def test_a_dead_workers_job_does_not_block(db: DbSession, shop: Shop, erase: Erase) -> None:
    job = Job(kind="transcribe", subject_id=shop.call, status=JobStatus.RUNNING)
    job.leased_until = NOW - timedelta(minutes=1)
    save(db, job)
    assert erase(shop.person) == 204


def test_if_a_recording_cannot_be_deleted_nothing_is(
    api: TestClient, owner: Headers, db: DbSession, shop: Shop
) -> None:
    db.commit()
    recording = recording_path(shop.data_dir, shop.call)
    recording.unlink()
    recording.mkdir()  # unlink fails on a folder
    seen = api.get(path(shop.person), headers=owner).json()["seen"]
    failed = api.post(path(shop.person), headers=owner, json={"seen": seen})
    assert failed.status_code == 500
    assert shop.count(Utterance) == 1


def test_an_unknown_contact(api: TestClient, owner: Headers) -> None:
    assert api.get(path(uuid4()), headers=owner).status_code == 404
    gone = api.post(path(uuid4()), headers=owner, json={"seen": "x"})
    assert gone.status_code == 404


def test_the_audit_holds_counts_only(shop: Shop, erase: Erase, audit: Audit) -> None:
    assert erase(shop.person) == 204
    [detail] = [detail for action, detail in audit() if action == "contact.erased"]
    assert detail["calls"] == 1
    assert all(isinstance(value, int) for value in detail.values())


def purge(sessions: SessionFactory, shop: Shop) -> Purged:
    shop.db.commit()
    with acting_for(BUSINESS_ID):
        result = asyncio.run(purge_expired(sessions, Eraser(all_actions(), shop.data_dir), NOW))
    shop.db.expire_all()
    return result


def test_only_what_is_too_old_is_purged(
    db: DbSession, shop: Shop, session_factory: SessionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO")
    long_known = shop.new_person(created_at=OLD)
    old = shop.new_call(long_known, started_at=OLD, ended_at=OLD)
    ours = shop.new_call(
        None, started_at=OLD, ended_at=OLD, source=CallSource.BROWSER, tester_id=shop.owner
    )
    regular = shop.new_person(created_at=OLD)
    first = shop.new_call(regular, started_at=OLD, ended_at=OLD)
    shop.new_call(regular)
    db.execute(update(Contact).where(Contact.id == shop.boss).values(created_at=OLD))
    shop.chat(created_at=OLD)
    recent = shop.chat()

    assert purge(session_factory, shop) == Purged(calls=3, contacts=1, postponed=0)

    assert db.get(Contact, long_known) is None
    for call in (old, ours, first):
        saved = db.get_one(Call, call)
        assert saved.erased_at is not None
        assert saved.interaction_id is None
        assert not recording_path(shop.data_dir, call).exists()
    # Someone who still calls stays known, and so does the owner.
    assert db.get_one(Call, first).contact_id == regular
    assert db.get(Contact, shop.boss) is not None
    assert shop.count(Utterance) == 2
    assert db.scalars(select(AssistantMessage.id)).all() == [recent]
    assert purge(session_factory, shop) == Purged(calls=0, contacts=0, postponed=0)
    assert "calls=3 contacts=1 postponed=0" in caplog.text
    assert "sentinel" not in caplog.text


def test_a_busy_call_is_purged_later_and_keeps_no_other(
    db: DbSession, shop: Shop, session_factory: SessionFactory
) -> None:
    busy, free = (shop.new_call(shop.person, started_at=OLD, ended_at=OLD) for _ in range(2))
    job = Job(kind="transcribe", subject_id=busy, status=JobStatus.RUNNING)
    job.leased_until = datetime.now(UTC) + timedelta(minutes=5)
    save(db, job)
    assert purge(session_factory, shop) == Purged(calls=1, contacts=0, postponed=1)
    assert db.get_one(Call, busy).erased_at is None
    assert db.get_one(Call, free).erased_at is not None


def test_what_cannot_be_purged_keeps_nothing_else(
    db: DbSession, shop: Shop, session_factory: SessionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    person = shop.new_person(created_at=OLD)
    broken, fine = (shop.new_call(person, started_at=OLD, ended_at=OLD) for _ in range(2))
    recording = recording_path(shop.data_dir, broken)
    recording.unlink()
    recording.mkdir()  # unlink fails on a folder
    shop.chat(created_at=OLD)
    assert purge(session_factory, shop) == Purged(calls=1, contacts=0, postponed=2)
    assert db.get_one(Call, broken).erased_at is None
    assert db.get_one(Call, fine).erased_at is not None
    assert db.scalars(select(AssistantMessage.id)).all() == []
    assert f"call_id={broken}" in caplog.text
    recording.rmdir()
    assert purge(session_factory, shop) == Purged(calls=1, contacts=1, postponed=0)


def test_one_business_that_cannot_be_purged_keeps_no_other(
    db: DbSession, shop: Shop, session_factory: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    second = add_business(db)
    db.commit()
    tried: list[UUID | None] = []

    async def fail(*_: object) -> None:
        tried.append(business_in_force())
        raise RuntimeError

    monkeypatch.setattr(purge_module, "purge_expired", fail)

    async def run() -> None:
        with suppress(TimeoutError):
            async with asyncio.timeout(0.5):
                await purge_forever(session_factory, Eraser(all_actions(), shop.data_dir))

    asyncio.run(run())
    assert len(tried) == 2
    assert set(tried) == {BUSINESS_ID, second}


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE approvals SET decided_by = NULL",
        "UPDATE approvals SET decision = 'declined'",
        "DELETE FROM approvals",
        "DELETE FROM orders",
        "UPDATE order_lines SET quantity = 1",
        "DELETE FROM audit_events",
    ],
)
def test_even_a_deletion_cannot_change_who_decided_what(
    db: DbSession, shop: Shop, statement: str
) -> None:
    proposal = shop.request("create_order", {"items": []}, Decision.APPROVED)
    approval = db.scalars(select(Approval).where(Approval.proposal_id == proposal)).one()
    save(db, Order(approval_id=approval.id))
    save(db, AuditEvent(action="a.b", entity_type="a", entity_id=proposal, detail={}))
    db.execute(text("SET LOCAL app.erasing = 'on'"))
    with pytest.raises(IntegrityError, match="rejected"):
        db.execute(text(statement))


def test_the_permission_ends_with_its_transaction(db: DbSession, shop: Shop) -> None:
    shop.request("create_order", {"items": []}, Decision.DECLINED)
    db.execute(text("SET LOCAL app.erasing = 'on'"))
    db.execute(text("UPDATE approvals SET reason = 'x'"))
    db.commit()
    with pytest.raises(IntegrityError, match="rejected"):
        db.execute(text("UPDATE approvals SET reason = 'y'"))


# Each of these is either deleted, cleared or meant to stay. A new link to a person or a call must
# be handled in `app/privacy/repository.py` before it is added here.
HANDLED = {
    "calls.contact_id",
    "run_people.contact_id",
    "consents.contact_id",
    "exchanges.call_id",
    "notifications.recipient_id",
    "field_values.call_id",
    "proposals.call_id",
    "usage_events.call_id",
    "utterances.call_id",
    "webhook_events.call_id",
}


def test_every_link_to_a_person_or_a_call_is_known_to_the_deletion() -> None:
    links = {
        f"{table.name}.{key.parent.name}"
        for table in Base.metadata.tables.values()
        for key in table.foreign_keys
        if key.column.table.name in ("contacts", "calls") and key.column.name == "id"
    }
    assert links == HANDLED
