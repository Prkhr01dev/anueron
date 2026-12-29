import asyncio
import hashlib
import hmac
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
import pytest
from cryptography.exceptions import InvalidTag
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session as DbSession

from app.actions.models import ProposalStatus
from app.calls.models import Call
from app.commerce.models import StockMovement, StockReason
from app.contacts.models import Consent, ConsentPurpose, Contact, ContactKind
from app.core.config import REPO_ROOT, Settings
from app.core.deps import SessionFactory
from app.core.language import Language
from app.core.phone import open_phone, seal_phone
from app.identity.models import Business
from app.jobs.models import Job, JobStatus
from app.jobs.runner import run_next
from app.notifications.jobs import message_jobs
from app.notifications.models import Notification, NotificationStatus
from app.notifications.templates import LANGUAGE_CODES, WORDING, render
from app.notifications.whatsapp import WhatsApp
from app.playbooks.files import read_playbooks
from app.playbooks.models import Playbook, PlaybookVersion
from app.registry import all_actions
from app.worker import settle
from tests.api.conftest import DATA, ORIGIN, Headers
from tests.db.world import (
    NOW,
    contact,
    new_call,
    new_proposal,
    product,
    save,
    suppression,
    user,
)

WEBHOOK = "/api/v1/webhooks/whatsapp"
TOKEN, APP_SECRET, VERIFY = "wa-token-sentinel", "app-secret-sentinel", "verify-token-sentinel-" * 2
SHOP_PHONE, OWNER_PHONE = "+910000000001", "+910000000002"
Json = dict[str, Any]
Q, SENDING, SENT, DELIVERED, FAILED, UNKNOWN, PREVIEW = (
    NotificationStatus.QUEUED,
    NotificationStatus.SENDING,
    NotificationStatus.SENT,
    NotificationStatus.DELIVERED,
    NotificationStatus.FAILED,
    NotificationStatus.UNKNOWN,
    NotificationStatus.PREVIEW,
)


def refusal(status: int, code: int | None = None) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": SHOP_PHONE}})


@dataclass
class FakeMeta:
    """Accepts every message, after giving the listed answers first."""

    answers: list[httpx.Response | Exception] = field(default_factory=list)
    sent: list[Json] = field(default_factory=list)
    before_answer: Callable[[], None] = lambda: None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://graph.facebook.com/v27.0/12345/messages"
        assert request.headers["Authorization"] == f"Bearer {TOKEN}"
        self.sent.append(json.loads(request.content))
        self.before_answer()
        if self.answers:
            answer = self.answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        return httpx.Response(200, json={"messages": [{"id": f"wamid.{len(self.sent)}"}]})


@pytest.fixture
def connected() -> bool:
    return True


@pytest.fixture
def settings(settings: Settings, connected: bool) -> Settings:
    account = {
        "whatsapp_access_token": SecretStr(TOKEN),
        "whatsapp_app_secret": SecretStr(APP_SECRET),
        "whatsapp_phone_number_id": "12345",
        "whatsapp_verify_token": SecretStr(VERIFY),
        "messages_enabled": True,
    }
    return settings.model_copy(update=account if connected else {})


@dataclass
class Shop:
    """An approved-to-be order from a shop, and an owner who both agreed to WhatsApp."""

    db: DbSession
    api: TestClient
    staff: Headers
    settings: Settings
    sessions: SessionFactory
    meta: FakeMeta
    version: UUID
    item: UUID
    contacts: dict[str, UUID]

    def propose(self, spec: Json | None = None, **changes: object) -> str:
        spec = spec or playbook("order-desk.yaml")
        call = save(
            self.db,
            new_call(self.version, contact_id=self.contacts["shop"], playbook_spec=spec),
        )
        payload = {"items": [{"product_id": str(self.item), "quantity": 10}]}
        content = {"original_payload": payload, "payload": payload} | changes
        proposal = save(self.db, new_proposal(call.id, ProposalStatus.READY, **content))
        self.db.commit()
        return f"/api/v1/proposals/{proposal.id}"

    def approve(self, url: str | None = None, version: int = 1) -> list[Json]:
        url = url or self.propose()
        response = self.api.post(f"{url}/approve", headers=self.staff, json={"version": version})
        assert response.status_code == 200, response.text
        messages: list[Json] = response.json()["notifications"]
        return messages

    def approve_for_shop_only(self) -> None:
        spec = playbook("order-desk.yaml")
        spec["notify"][0]["to"] = ["contact"]
        self.approve(self.propose(spec))

    def work(self, *, connected: bool = True) -> None:
        """As the worker does, including its clean-up, until nothing is due."""

        async def run() -> None:
            account = self.settings.whatsapp
            assert account
            client = WhatsApp(account, httpx.MockTransport(self.meta)) if connected else None
            kinds = message_jobs(self.sessions, self.settings, client)
            while await run_next(self.sessions, kinds):
                pass
            await settle(self.sessions)
            if client:
                await client.aclose()

        asyncio.run(run())

    def make_due(self) -> None:
        self.db.execute(update(Job).values(run_after=datetime.now(UTC)))
        self.db.commit()

    def messages(self) -> list[tuple[NotificationStatus, str | None]]:
        self.db.rollback()
        rows = self.db.execute(
            select(Notification.status, Notification.reason).order_by(Notification.id)
        )
        return [(row.status, row.reason) for row in rows]

    def report(self, *statuses: tuple[str, str], **extra: object) -> int:
        events = [{"id": message, "status": status, **extra} for message, status in statuses]
        value = {"messaging_product": "whatsapp", "statuses": events}
        return self.post({"entry": [{"id": "1", "changes": [{"value": value}]}]})

    def post(self, event: Json) -> int:
        body = json.dumps(event, ensure_ascii=False).encode()
        return self.deliver(body, **{"X-Hub-Signature-256": sign(body)})

    def deliver(self, body: bytes, **headers: str) -> int:
        """As Meta calls: with no Origin and no cookie."""
        meta = TestClient(self.api.app, base_url=ORIGIN)
        reply: httpx.Response = meta.post(WEBHOOK, content=body, headers=headers)
        return reply.status_code


def sign(body: bytes) -> str:
    return "sha256=" + hmac.new(APP_SECRET.encode(), body, hashlib.sha256).hexdigest()


def playbook(name: str) -> Json:
    folder = DATA if name == "visit-booking.yaml" else REPO_ROOT / "playbooks"
    return read_playbooks(folder)[name].model_dump(mode="json", by_alias=True)


def person(db: DbSession, settings: Settings, phone: str, **values: object) -> UUID:
    sealed = seal_phone(phone, settings)
    sealed_values = {
        "phone_encrypted": sealed.encrypted,
        "phone_hash": sealed.hash,
        "phone_last4": sealed.last4,
    }
    saved = save(db, contact(**sealed_values, **values))
    yesterday = datetime.now(UTC) - timedelta(days=1)
    agreed = Consent(
        contact_id=saved.id, purpose=ConsentPurpose.WHATSAPP, method="form", granted_at=yesterday
    )
    save(db, agreed)
    return saved.id


@pytest.fixture
def shop(
    db: DbSession,
    api: TestClient,
    manager: Headers,
    settings: Settings,
    session_factory: SessionFactory,
) -> Shop:
    staff = save(db, user()).id
    book = save(db, Playbook(key="order-desk", name="Order desk")).id
    version = save(
        db,
        PlaybookVersion(playbook_id=book, version=1, spec={}, published_at=NOW, published_by=staff),
    ).id
    item = save(db, product(name="Washing powder 1 kg")).id
    save(
        db,
        StockMovement(
            product_id=item, change=100, reason=StockReason.OPENING_STOCK, imported_by=staff
        ),
    )
    contacts = {
        "owner": person(
            db, settings, OWNER_PHONE, kind=ContactKind.OWNER, name="Owner", language="en-IN"
        ),
        "shop": person(db, settings, SHOP_PHONE, name="Asha Stores"),
    }
    db.commit()
    return Shop(db, api, manager, settings, session_factory, FakeMeta(), version, item, contacts)


def test_approval_queues_the_final_quantities_for_owner_and_contact(shop: Shop) -> None:
    url = shop.propose()
    edit = {"items": [{"product_id": str(shop.item), "quantity": 12}]}
    shop.api.put(url, headers=shop.staff, json={"version": 1, "payload": edit})
    assert shop.messages() == []

    messages = shop.approve(url, version=2)
    assert [(each["recipient"], each["status"]) for each in messages] == [
        ("owner", "queued"),
        ("contact", "queued"),
    ]
    assert messages[0]["text"] == (
        "Order confirmed by अन्यूरॉन. Items: Washing powder 1 kg × 12 packet. Thank you."
    )
    # The shop has no language of its own, so the playbook's first one is used.
    assert "Washing powder 1 kg × 12 packet" in messages[1]["text"]
    assert messages[1]["text"].startswith("ऑर्डर पक्का हो गया है।")
    assert shop.approve(url, version=2) == messages

    shop.work()
    sent = {each["to"]: each["template"] for each in shop.meta.sent}
    assert set(sent) == {OWNER_PHONE, SHOP_PHONE}
    assert sent[OWNER_PHONE] == {
        "name": "order_confirmed",
        "language": {"code": "en"},
        "components": [
            {
                "type": "body",
                "parameters": [
                    {"type": "text", "text": "अन्यूरॉन"},
                    {"type": "text", "text": "Washing powder 1 kg × 12 packet"},
                ],
            }
        ],
    }
    assert shop.messages() == [(SENT, None), (SENT, None)]
    shop.make_due()
    shop.work()
    assert len(shop.meta.sent) == 2


def test_declining_creates_no_message(shop: Shop) -> None:
    body = {"version": 1, "reason": "Wrong shop"}
    reply = shop.api.post(f"{shop.propose()}/decline", headers=shop.staff, json=body)
    assert (reply.status_code, reply.json()["notifications"]) == (200, [])
    assert shop.db.scalars(select(Job)).all() == []


def planned(shop: Shop, url: str) -> list[Json]:
    shown: list[Json] = shop.api.get(url, headers=shop.staff).json()["planned_messages"]
    return shown


def test_what_approval_would_send_is_what_it_sends(shop: Shop) -> None:
    url = shop.propose()
    before = planned(shop, url)
    assert [each["recipient"] for each in before] == ["owner", "contact"]
    assert {each["reason"] for each in before} == {None}
    reply = shop.api.post(f"{url}/approve", headers=shop.staff, json={"version": 1}).json()
    keys = ("recipient", "recipient_name", "template", "status", "reason", "text")
    assert [{key: each[key] for key in keys} for each in reply["notifications"]] == before
    assert reply["planned_messages"] == planned(shop, url) == []


def test_it_is_said_before_who_would_not_get_a_message(shop: Shop) -> None:
    url = shop.propose()
    shop.db.execute(delete(Consent).where(Consent.contact_id == shop.contacts["shop"]))
    phone_hash = shop.db.get_one(Contact, shop.contacts["owner"]).phone_hash
    save(shop.db, suppression(phone_hash=phone_hash))
    shop.db.commit()
    assert [(each["recipient"], each["reason"]) for each in planned(shop, url)] == [
        ("owner", "suppressed"),
        ("contact", "no_consent"),
    ]
    assert shop.messages() == []


def test_an_incomplete_request_names_who_would_be_told(shop: Shop) -> None:
    unclear = {"items": [{"product_id": str(shop.item), "quantity": None}]}
    before = planned(shop, shop.propose(original_payload=unclear, payload=unclear))
    assert [(each["recipient"], each["text"]) for each in before] == [
        ("owner", None),
        ("contact", None),
    ]


@pytest.mark.parametrize("connected", [False])
def test_without_credentials_only_a_preview_is_planned(shop: Shop) -> None:
    assert {each["status"] for each in planned(shop, shop.propose())} == {"preview"}


def test_an_older_playbook_plans_no_message(shop: Shop) -> None:
    assert planned(shop, shop.propose({"retired": True})) == []


def test_a_failure_while_queueing_undoes_the_approval(
    shop: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def crash(*_: object) -> None:
        raise RuntimeError

    monkeypatch.setattr("app.notifications.service.enqueue", crash)
    url = shop.propose()
    reply = shop.api.post(f"{url}/approve", headers=shop.staff, json={"version": 1})
    assert reply.status_code == 500
    assert shop.api.get(url, headers=shop.staff).json()["status"] == "ready"
    assert shop.api.get("/api/v1/orders", headers=shop.staff).json()["items"] == []
    assert shop.messages() == []


@pytest.mark.parametrize("connected", [False])
def test_without_credentials_there_is_only_a_preview(shop: Shop) -> None:
    messages = shop.approve()
    assert [each["status"] for each in messages] == ["preview", "preview"]
    assert "× 10 packet" in messages[0]["text"]
    assert shop.db.scalars(select(Job)).all() == []


@pytest.mark.parametrize(
    "missing",
    [
        "whatsapp_access_token",
        "whatsapp_app_secret",
        "whatsapp_phone_number_id",
        "messages_enabled",
    ],
)
def test_every_whatsapp_setting_is_needed_to_send(settings: Settings, missing: str) -> None:
    assert settings.whatsapp
    assert settings.model_copy(update={missing: None}).whatsapp is None


def test_a_playbook_nobody_has_heard_of_sends_its_own_template(shop: Shop) -> None:
    spec = playbook("visit-booking.yaml")
    spec["actions"][0]["approve"] = "manager"
    payload = {"callback_on": "2026-12-28"}
    url = shop.propose(spec, action="request_callback", original_payload=payload, payload=payload)
    [message] = shop.approve(url)
    assert (message["recipient"], message["template"]) == ("contact", "visit_booked")
    assert message["text"] == ("Request confirmed by Example Clinic. Date: 28-12-2026. Thank you.")


def test_a_playbook_without_a_matching_rule_sends_nothing(shop: Shop) -> None:
    spec: Json = playbook("order-desk.yaml") | {"notify": []}
    assert shop.approve(shop.propose(spec)) == []


def test_one_person_gets_one_message(shop: Shop) -> None:
    shop.contacts["shop"] = shop.contacts["owner"]
    spec = playbook("order-desk.yaml")
    spec["notify"].append(spec["notify"][0] | {"to": ["owner"]})
    assert len(shop.approve(shop.propose(spec))) == 1


def test_a_call_without_a_contact_tells_only_the_owner(shop: Shop) -> None:
    url = shop.propose()
    shop.db.execute(update(Call).values(contact_id=None))
    shop.db.commit()
    assert [each["recipient"] for each in shop.approve(url)] == ["owner"]


@pytest.mark.parametrize("reason", ["no_consent", "withdrawn", "not_yet", "suppressed"])
def test_consent_is_checked_again_before_sending(shop: Shop, reason: str) -> None:
    shop.approve_for_shop_only()
    now, db = datetime.now(UTC), shop.db
    match reason:
        case "no_consent":
            db.execute(delete(Consent).where(Consent.purpose == ConsentPurpose.WHATSAPP))
            save(
                db,
                Consent(
                    contact_id=shop.contacts["shop"],
                    purpose=ConsentPurpose.AI_CALL,
                    method="form",
                    granted_at=NOW,
                ),
            )
        case "withdrawn":
            db.execute(update(Consent).values(withdrawn_at=now))
        case "not_yet":
            db.execute(update(Consent).values(granted_at=now + timedelta(days=1)))
        case "suppressed":
            phone_hash = db.get_one(Contact, shop.contacts["shop"]).phone_hash
            save(db, suppression(phone_hash=phone_hash))
    db.commit()
    shop.work()
    expected = "suppressed" if reason == "suppressed" else "no_consent"
    assert shop.messages() == [(FAILED, expected)]
    assert shop.meta.sent == []


def forbid(shop: Shop) -> None:
    shop.db.execute(update(Business).values(may_reach_people=False))
    shop.db.commit()


def test_without_the_operators_permission_an_approval_only_previews(shop: Shop) -> None:
    forbid(shop)
    assert {message["status"] for message in shop.approve()} == {"preview"}
    shop.work()
    assert shop.meta.sent == []


def test_taking_the_permission_back_stops_queued_messages(shop: Shop) -> None:
    shop.approve()
    forbid(shop)
    shop.work()
    assert shop.meta.sent == []
    assert shop.messages() == [(FAILED, "not_allowed")] * 2


def test_switching_messages_off_stops_queued_ones(shop: Shop) -> None:
    shop.approve_for_shop_only()
    shop.work(connected=False)
    assert shop.messages() == [(FAILED, "messages_off")]


@pytest.mark.parametrize(
    "answer", [refusal(429), refusal(400, 130429), refusal(400, 131056), refusal(403, 4)]
)
def test_a_temporary_refusal_is_tried_again(shop: Shop, answer: httpx.Response) -> None:
    shop.meta.answers = [answer]
    shop.approve_for_shop_only()
    shop.work()
    assert (shop.messages(), len(shop.meta.sent)) == ([(Q, None)], 1)
    shop.make_due()
    shop.work()
    assert (shop.messages(), len(shop.meta.sent)) == ([(SENT, None)], 2)


def test_it_gives_up_after_four_refusals(shop: Shop) -> None:
    shop.meta.answers = [refusal(400, 130429) for _ in range(9)]
    shop.approve_for_shop_only()
    for _ in range(6):
        shop.make_due()
        shop.work()
    assert (shop.messages(), len(shop.meta.sent)) == ([(FAILED, "whatsapp_130429")], 4)


@pytest.mark.parametrize(
    ("answer", "status", "reason"),
    [
        (refusal(400, 132001), FAILED, "whatsapp_132001"),
        (refusal(401, 190), FAILED, "whatsapp_190"),
        (httpx.Response(404, text="<html>"), FAILED, "whatsapp_http_404"),
        (httpx.ReadTimeout("slow"), UNKNOWN, "whatsapp_timeout"),
        (httpx.ConnectTimeout("slow"), UNKNOWN, "whatsapp_timeout"),
        (httpx.ReadError("cut"), UNKNOWN, "whatsapp_no_answer"),
        (refusal(500, 131000), UNKNOWN, "whatsapp_http_500"),
        (refusal(503, 130429), UNKNOWN, "whatsapp_http_503"),
        (refusal(408), UNKNOWN, "whatsapp_http_408"),
        (httpx.Response(302, headers={"Location": "/"}), UNKNOWN, "whatsapp_http_302"),
        (httpx.Response(200, text="ok"), UNKNOWN, "whatsapp_bad_reply"),
        (httpx.Response(200, json={"messages": []}), UNKNOWN, "whatsapp_bad_reply"),
    ],
)
def test_other_results_are_final(
    shop: Shop,
    caplog: pytest.LogCaptureFixture,
    answer: httpx.Response | Exception,
    status: NotificationStatus,
    reason: str,
) -> None:
    shop.meta.answers = [answer]
    shop.approve_for_shop_only()
    for _ in range(3):
        shop.make_due()
        shop.work()
    assert (shop.messages(), len(shop.meta.sent)) == ([(status, reason)], 1)
    for private in (SHOP_PHONE.strip("+"), TOKEN):
        assert private not in caplog.text


def test_sending_is_saved_before_the_request(shop: Shop) -> None:
    seen: list[object] = []
    shop.meta.before_answer = lambda: seen.extend(shop.messages())
    shop.approve_for_shop_only()
    shop.work()
    assert seen == [(SENDING, None)]


@pytest.mark.parametrize("attempts", [1, 4])
def test_a_worker_that_dies_while_sending_never_sends_twice(shop: Shop, attempts: int) -> None:
    shop.approve_for_shop_only()
    ago = datetime.now(UTC) - timedelta(seconds=1)
    shop.db.execute(update(Notification).values(status=SENDING))
    shop.db.execute(
        update(Job).values(status=JobStatus.RUNNING, attempts=attempts, leased_until=ago)
    )
    shop.db.commit()
    shop.work()
    assert (shop.messages(), shop.meta.sent) == ([(UNKNOWN, "worker_stopped")], [])


def test_a_number_that_cannot_be_opened_was_never_sent(shop: Shop) -> None:
    shop.approve_for_shop_only()
    shop.db.execute(update(Contact).values(phone_encrypted=bytes(40)))
    shop.db.commit()
    shop.work()
    assert ([status for status, _ in shop.messages()], shop.meta.sent) == ([FAILED], [])


def test_a_result_that_cannot_be_saved_becomes_unknown(
    shop: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def crash(*_: object, **__: object) -> None:
        raise RuntimeError

    monkeypatch.setattr("app.notifications.jobs._save", crash)
    shop.approve_for_shop_only()
    shop.work()
    assert (shop.messages(), len(shop.meta.sent)) == ([(UNKNOWN, "unexpected")], 1)


def test_the_order_and_the_proposal_show_delivery_but_no_number(
    shop: Shop, caplog: pytest.LogCaptureFixture
) -> None:
    url = shop.propose()
    shop.approve(url)
    shop.work()
    assert shop.report(("wamid.1", "delivered"), recipient_id=OWNER_PHONE) == 200
    proposal = shop.api.get(url, headers=shop.staff)
    orders = shop.api.get("/api/v1/orders", headers=shop.staff)
    [order] = orders.json()["items"]
    assert order["notifications"] == proposal.json()["notifications"]
    assert {each["status"] for each in order["notifications"]} == {"delivered", "sent"}
    for text in (proposal.text, orders.text, caplog.text):
        assert "91000000000" not in text


@pytest.mark.parametrize(
    ("connected", "event", "status", "reason"),
    [
        (True, "sent", "sent", None),
        (True, "delivered", "delivered", None),
        (True, "failed", "failed", "whatsapp_131026"),
        (False, None, "preview", None),
    ],
    ids=["sent", "delivered", "failed", "not connected"],
)
def test_the_page_of_an_order_gets_the_status_of_its_message(
    shop: Shop, event: str | None, status: str, reason: str | None
) -> None:
    shop.approve_for_shop_only()
    if event:
        shop.work()
        problem = {"errors": [{"code": 131026}]}
        assert shop.report(("wamid.1", event), **problem) == 200
    [listed] = shop.api.get("/api/v1/orders", headers=shop.staff).json()["items"]
    order = shop.api.get(f"/api/v1/orders/{listed['id']}", headers=shop.staff).json()
    [message] = order["notifications"]
    assert (message["status"], message["reason"]) == (status, reason)
    assert "Washing powder 1 kg × 10 packet" in message["text"]
    assert listed["notifications"] == order["notifications"]


@pytest.mark.parametrize(
    ("events", "status"),
    [
        (["sent", "delivered", "read"], DELIVERED),
        (["read", "delivered", "sent"], DELIVERED),
        (["delivered", "failed"], DELIVERED),
        (["failed", "sent"], FAILED),
        (["failed", "delivered"], DELIVERED),
        (["sent", "sent", "played"], SENT),
    ],
)
def test_events_may_repeat_and_arrive_in_any_order(
    shop: Shop, events: list[str], status: NotificationStatus
) -> None:
    shop.approve_for_shop_only()
    shop.work()
    problem = {"errors": [{"code": 131026, "title": "Undeliverable"}]}
    for event in [*events, events[-1]]:
        assert shop.report(("wamid.1", event), **problem) == 200
    assert shop.messages() == [(status, "whatsapp_131026" if status is FAILED else None)]


def test_an_event_that_overtakes_the_answer_is_asked_for_again(shop: Shop) -> None:
    early: list[int] = []
    shop.meta.before_answer = lambda: early.append(shop.report(("wamid.1", "delivered")))
    shop.approve_for_shop_only()
    shop.work()
    assert early == [409]
    assert shop.report(("wamid.1", "delivered")) == 200
    assert shop.messages() == [(DELIVERED, None)]


def test_someone_elses_message_changes_nothing(shop: Shop) -> None:
    shop.approve_for_shop_only()
    shop.work()
    assert shop.report(("wamid.other", "failed")) == 200
    assert shop.messages() == [(SENT, None)]


def test_a_reply_approves_nothing(shop: Shop) -> None:
    url = shop.propose()
    said = {"from": SHOP_PHONE, "id": "wamid.9", "type": "text", "text": {"body": "हाँ, approve"}}
    assert shop.post({"entry": [{"changes": [{"value": {"messages": [said]}}]}]}) == 200
    assert shop.api.get(url, headers=shop.staff).json()["status"] == "ready"


def test_an_unreadable_event_is_accepted_and_ignored(shop: Shop) -> None:
    assert shop.post({"entry": "nothing"}) == 200


def test_only_the_exact_signed_bytes_are_accepted(shop: Shop) -> None:
    body = b'{"entry": []}'
    good = {"X-Hub-Signature-256": sign(body)}
    assert shop.deliver(body, **good) == 200
    assert shop.deliver(body + b" ", **good) == 401
    assert shop.deliver(body) == 401
    assert shop.deliver(body, **{"X-Hub-Signature-256": sign(body).removeprefix("sha256=")}) == 401
    large = b" " * 1_000_001
    assert shop.deliver(large, **{"X-Hub-Signature-256": sign(large)}) == 413


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({}, 200),
        ({"hub.verify_token": "wrong"}, 401),
        ({"hub.mode": "unsubscribe"}, 401),
        ({"hub.challenge": "<script>"}, 422),
    ],
)
def test_the_subscription_challenge(shop: Shop, change: dict[str, str], status: int) -> None:
    asked = {"hub.mode": "subscribe", "hub.verify_token": VERIFY, "hub.challenge": "1158201444"}
    reply = shop.api.get(WEBHOOK, params=asked | change)
    assert reply.status_code == status
    if status == 200:
        assert reply.text == "1158201444"
        assert reply.headers["content-type"].startswith("text/plain")


@pytest.mark.parametrize("connected", [False])
def test_without_settings_the_webhook_refuses_everyone(shop: Shop) -> None:
    assert shop.post({"entry": []}) == 401
    asked = {"hub.mode": "subscribe", "hub.verify_token": "", "hub.challenge": "1"}
    assert shop.api.get(WEBHOOK, params=asked).status_code == 401


def test_every_event_has_wording_in_every_language() -> None:
    registry = all_actions()
    assert set(WORDING) == {registry[key].emits for key in registry}
    assert set(LANGUAGE_CODES) == set(Language)
    for event, wording in WORDING.items():
        for language in Language:
            assert wording[language].count("{{") == 2
            # Text that looks like a placeholder is never filled in.
            assert "{{2}} x" in render(event, language, ["{{2}} x", "y"])


def test_a_saved_number_opens_only_with_its_own_hash(settings: Settings) -> None:
    sealed, other = seal_phone(SHOP_PHONE, settings), seal_phone(OWNER_PHONE, settings)
    assert open_phone(sealed.encrypted, sealed.hash, settings) == SHOP_PHONE
    with pytest.raises(InvalidTag):
        open_phone(sealed.encrypted, other.hash, settings)
