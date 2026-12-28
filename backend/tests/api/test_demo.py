"""The public demo: what a stranger without a login can see, and above all what they cannot."""

import asyncio
import io
import wave
from collections.abc import Iterator
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session as DbSession

from app.actions.models import ProposalStatus
from app.calls.models import Call, CallSource, CallState, Speaker
from app.calls.recording import recording_path
from app.contacts.models import Consent, ConsentPurpose
from app.core.config import REPO_ROOT, Settings
from app.core.deps import SessionFactory
from app.core.limits import Limits
from app.core.rate_limit import RateLimiter
from app.core.schemas import IST
from app.demo.access import demo_session, pass_for
from app.evidence.models import ValueEvidence, ValueStatus
from app.evidence.phones import HIDDEN
from app.main import create_app
from app.playbooks.files import read_playbooks
from app.playbooks.models import Playbook, PlaybookVersion
from tests.api.conftest import ORIGIN
from tests.conftest import BUSINESS_ID
from tests.db.world import (
    add_business,
    contact,
    new_call,
    new_proposal,
    new_utterance,
    new_value,
    save,
    user,
)
from tests.fake_sarvam import stereo

CALLS = "/api/v1/demo/calls"
LATE = datetime(2026, 12, 20, 0, 5, tzinfo=IST)
PRIVATE = "sentinel"
KEY = "demo-key-for-tests-only-0123456789"
VISIT = "/api/v1/demo/visit"
Json = dict[str, Any]


@pytest.fixture
def demo_app(settings: Settings) -> FastAPI:
    changes = {"demo_business_id": BUSINESS_ID, "demo_key": SecretStr(KEY)}
    return create_app(settings.model_copy(update=changes))


@pytest.fixture
def visitor(demo_app: FastAPI) -> Iterator[TestClient]:
    """Somebody who opened the private link."""
    with TestClient(demo_app, base_url=ORIGIN) as client:
        assert client.post(VISIT, json={"key": KEY}).status_code == 204
        yield client


class Desk:
    def __init__(self, db: DbSession, settings: Settings) -> None:
        self.db, self.settings = db, settings
        playbooks = read_playbooks(REPO_ROOT / "playbooks").values()
        [spec] = [each for each in playbooks if each.key == "order-desk"]
        self.spec = spec.model_dump(mode="json", by_alias=True)
        # Calls that may name an address are never shown, which `test_evidence` checks.
        fields = self.spec["fields"]
        self.spec["fields"] = [each for each in fields if each["type"] != "address"]
        playbook = save(db, Playbook(key="any", name="Any")).id
        self.version = save(db, PlaybookVersion(playbook_id=playbook, version=1, spec={})).id
        self.person = save(db, contact(name=PRIVATE, phone_last4="9876")).id
        consent = Consent(
            contact_id=self.person,
            purpose=ConsentPurpose.PUBLIC_DEMO,
            method="form",
            granted_at=LATE,
        )
        self.consent = save(db, consent)

    def call(self, **changes: object) -> UUID:
        """Sixty seconds long, recorded, and public unless said otherwise."""
        defaults: Json = {
            "playbook_spec": self.spec,
            "contact_id": self.person,
            "is_public_demo": True,
            "state": CallState.COMPLETED,
            "started_at": LATE,
            "recording_ms": 60_000,
            "cost_paise": 777,
        }
        call = save(self.db, new_call(self.version, **defaults | changes)).id
        path = recording_path(self.settings.data_dir, call)
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(stereo(60_000))
        self.db.commit()
        return call

    def says(self, call: UUID, seq: int, text: str, speaker: Speaker = Speaker.CONTACT) -> UUID:
        """Two seconds long, two seconds after the last."""
        start = seq * 4000
        line = new_utterance(
            call, seq=seq, text=text, speaker=speaker, start_ms=start, end_ms=start + 2000
        )
        return save(self.db, line).id

    def value(
        self, call: UUID, heard: UUID, value: object, key: str = "items", index: int = 0
    ) -> UUID:
        answer = save(
            self.db,
            new_value(
                call, field_key=key, item_index=index, value=value, status=ValueStatus.NEEDS_REVIEW
            ),
        )
        evidence = ValueEvidence(field_value_id=answer.id, utterance_id=heard, call_id=call)
        save(self.db, evidence)
        answer.status, answer.confirmed_by_utterance_id = ValueStatus.VERIFIED, heard
        self.db.commit()
        return answer.id

    def order(self) -> tuple[UUID, UUID]:
        call = self.call()
        line = {"name": "पाउडर", "quantity": 10, "unit": "पैकेट", "item": "Powder"}
        value = self.value(
            call, self.says(call, 1, "दस पैकेट पाउडर"), line | {"item_id": str(uuid4())}
        )
        proposal = new_proposal(
            call,
            ProposalStatus.READY,
            action="create_order",
            original_payload={"note": PRIVATE},
            payload={"note": PRIVATE},
        )
        save(self.db, proposal)
        self.db.commit()
        return call, value


@pytest.fixture
def desk(db: DbSession, settings: Settings) -> Desk:
    return Desk(db, settings)


def clip_of(value: UUID) -> str:
    return f"/api/v1/demo/values/{value}/clip"


def test_a_visitor_sees_a_call_its_answers_and_its_request(desk: Desk, visitor: TestClient) -> None:
    call, value = desk.order()
    listed = visitor.get(CALLS).json()
    heading = {
        "id": str(call),
        "playbook": desk.spec["name"],
        "outcome": "completed",
        "day": "2026-12-20",
    }
    label = {"respondents": "Simulated respondents"}
    assert listed == label | {"items": [heading], "next_before": None}
    # Compared whole, so a field added later must be reviewed here (SECURITY A5).
    asked = next(field for field in desk.spec["fields"] if field["key"] == "items")
    assert visitor.get(f"{CALLS}/{call}").json() == label | heading | {
        "values": [
            {
                "id": str(value),
                "question": asked["ask"],
                "type": "line_items",
                "status": "verified",
                "value": {"name": "पाउडर", "quantity": 10, "unit": "पैकेट", "item": "Powder"},
                "quotes": [{"speaker": "contact", "text": "दस पैकेट पाउडर"}],
                "has_clip": True,
            }
        ],
        "requests": [{"action": "create_order", "status": "ready"}],
    }


def test_only_the_private_link_opens_the_demo(desk: Desk, demo_app: FastAPI) -> None:
    call, value = desk.order()
    pages = (CALLS, f"{CALLS}/{call}", clip_of(value))
    with TestClient(demo_app, base_url=ORIGIN) as stranger:
        assert [stranger.get(page).status_code for page in pages] == [401] * 3
        for key in ("", KEY[:-1], KEY + "x"):
            assert stranger.post(VISIT, json={"key": key}).status_code == 401
        stranger.cookies.set("anueron_demo", KEY)
        assert stranger.get(CALLS).status_code == 401
        stranger.cookies.clear()
        opened = stranger.post(VISIT, json={"key": KEY})
        assert opened.status_code == 204
        cookie = opened.headers["set-cookie"]
        assert KEY not in cookie
        assert all(part in cookie for part in ("HttpOnly", "Secure", "Path=/api/v1/demo;"))
        assert [stranger.get(page).status_code for page in pages] == [200] * 3
        demo_app.state.settings.demo_key = SecretStr("another" + KEY)
        assert stranger.get(CALLS).status_code == 401


def test_guessing_the_key_is_limited(demo_app: FastAPI) -> None:
    with TestClient(demo_app, base_url=ORIGIN) as stranger:
        tries = [stranger.post(VISIT, json={"key": "guess"}).status_code for _ in range(11)]
    assert tries == [401] * 10 + [429]


def test_without_a_key_there_is_no_demo(desk: Desk, settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"demo_business_id": BUSINESS_ID}))
    with TestClient(app, base_url=ORIGIN) as stranger:
        assert stranger.get(CALLS).status_code == 404
        assert stranger.post(VISIT, json={"key": KEY}).status_code == 404


def test_a_clip_is_a_few_seconds_long(desk: Desk, visitor: TestClient) -> None:
    _, value = desk.order()
    clip = visitor.get(clip_of(value))
    assert (clip.status_code, clip.headers["cache-control"]) == (200, "no-store")
    with wave.open(io.BytesIO(clip.content)) as audio:
        assert audio.getnframes() / audio.getframerate() == 3
    part = visitor.get(clip_of(value), headers={"Range": "bytes=0-9"})
    assert (part.status_code, len(part.content)) == (206, 10)


@pytest.mark.parametrize(
    "changes",
    [
        {"is_public_demo": False},
        {"contact_id": None, "source": CallSource.BROWSER},
        {"state": CallState.PROCESSING},
    ],
    ids=["not-public", "nobody-agreed", "unfinished"],
)
def test_any_other_call_does_not_exist(
    desk: Desk, visitor: TestClient, db: DbSession, changes: Json
) -> None:
    call, value = desk.order()
    if "source" in changes:
        changes = changes | {"tester_id": save(db, user()).id}
    db.execute(update(Call).values(**changes))
    db.commit()
    assert_hidden(visitor, call, value)


def test_a_withdrawn_consent_hides_the_call_at_once(
    desk: Desk, visitor: TestClient, db: DbSession
) -> None:
    call, value = desk.order()
    assert visitor.get(clip_of(value)).status_code == 200
    desk.consent.withdrawn_at = LATE
    db.commit()
    assert_hidden(visitor, call, value)


def test_consent_to_be_called_is_not_consent_to_be_shown(
    desk: Desk, visitor: TestClient, db: DbSession
) -> None:
    call, value = desk.order()
    desk.consent.purpose = ConsentPurpose.AI_CALL
    db.commit()
    assert_hidden(visitor, call, value)


def assert_hidden(visitor: TestClient, call: UUID, value: UUID) -> None:
    assert visitor.get(CALLS).json()["items"] == []
    assert visitor.get(f"{CALLS}/{call}").status_code == 404
    assert visitor.get(clip_of(value)).status_code == 404


def test_without_a_chosen_business_there_is_no_demo(desk: Desk, api: TestClient) -> None:
    call, value = desk.order()
    for path in (CALLS, f"{CALLS}/{call}", clip_of(value)):
        assert api.get(path).status_code == 404


def test_a_phone_number_is_neither_shown_nor_played(desk: Desk, visitor: TestClient) -> None:
    call = desk.call()
    first = desk.says(call, 1, "मेरा नंबर 98765")
    desk.says(call, 2, "जी", Speaker.AGENT)
    second = desk.says(call, 3, "43210 है")
    clean = desk.says(call, 8, "दस पैकेट")
    number = desk.value(call, first, "फ़ोन 9876543210")
    desk.value(call, second, 9876543210, key="needed_by")
    kept = desk.value(call, clean, "दस", index=1)
    body = visitor.get(f"{CALLS}/{call}")
    assert not any(part in body.text for part in ("98765", "43210"))
    assert HIDDEN in body.text
    clips = {value["id"]: value["has_clip"] for value in body.json()["values"]}
    assert (clips[str(number)], clips[str(kept)]) == (False, True)
    assert visitor.get(clip_of(number)).status_code == 404
    assert visitor.get(clip_of(kept)).status_code == 200


def test_a_number_spoken_at_the_edge_of_a_clip_stops_it(desk: Desk, visitor: TestClient) -> None:
    call = desk.call()
    heard = desk.says(call, 1, "दस पैकेट")
    # Starts within the half second that a clip adds after the words.
    line = new_utterance(call, seq=2, text="9876543210", start_ms=6300, end_ms=8000)
    save(desk.db, line)
    value = desk.value(call, heard, "दस")
    assert visitor.get(clip_of(value)).status_code == 404


def test_a_deleted_recording_leaves_the_words(desk: Desk, visitor: TestClient) -> None:
    call, value = desk.order()
    recording_path(desk.settings.data_dir, call).unlink()
    [shown] = visitor.get(f"{CALLS}/{call}").json()["values"]
    assert (shown["has_clip"], visitor.get(clip_of(value)).status_code) == (False, 404)


def test_each_address_has_a_limit(desk: Desk, visitor: TestClient, demo_app: FastAPI) -> None:
    _, value = desk.order()
    limits: Limits = demo_app.state.limits
    limits.demo_clip_by_ip = RateLimiter(1, 60)
    assert [visitor.get(clip_of(value)).status_code for _ in range(2)] == [200, 429]
    limits.demo_by_ip = RateLimiter(1, 60)
    assert [visitor.get(CALLS).status_code for _ in range(2)] == [200, 429]


def test_a_public_call_of_another_business_is_not_in_the_demo(
    desk: Desk, visitor: TestClient, db: DbSession
) -> None:
    mine = desk.call()
    add_business(db)
    theirs = Desk(db, desk.settings).call()
    db.commit()
    assert [each["id"] for each in visitor.get(CALLS).json()["items"]] == [str(mine)]
    assert visitor.get(f"{CALLS}/{theirs}").status_code == 404


def test_the_database_refuses_a_change_from_a_demo_route(
    desk: Desk, settings: Settings, session_factory: SessionFactory
) -> None:
    call = desk.call()
    chosen = settings.model_copy(
        update={"demo_business_id": BUSINESS_ID, "demo_key": SecretStr(KEY)}
    )
    admitted = pass_for(chosen, KEY)

    async def change() -> None:
        async for session in demo_session(session_factory, chosen, Limits(), "address", admitted):
            await session.execute(update(Call).where(Call.id == call).values(cost_paise=0))

    with pytest.raises(DBAPIError, match="read-only transaction"):
        asyncio.run(change())
