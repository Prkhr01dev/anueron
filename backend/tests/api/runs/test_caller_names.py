"""What callers call themselves: kept only if they said it, shown beside their number (FR-4)."""

import asyncio
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.callers.jobs import CallerJobs
from app.callers.models import Named, SaidName
from app.calls.models import CallSource, Speaker
from app.core.config import SpendCaps
from app.core.deps import SessionFactory
from app.core.tenancy import acting_for
from app.jobs.models import Job
from app.playbooks.models import PlaybookVersion
from app.sarvam.chat import LanguageModels
from app.sarvam.usage import Spending
from tests.api.conftest import Headers
from tests.api.runs.steps import Json
from tests.conftest import BUSINESS_ID
from tests.db.world import contact, new_call, new_utterance, save, user
from tests.fake_sarvam import ACCOUNT, FakeSarvam

NOBODY = {"whose": "nobody", "line": "", "name": ""}
ASKED = "A: आपका शुभ नाम? आपकी दुकान का नाम?"
SAID = "C: मैं रमेश, गुप्ता जनरल स्टोर से।"


def said(line: int, name: str, whose: str = "their_own") -> dict[str, str]:
    return {"whose": whose, "line": f"u{line}", "name": name}


BOTH = {"person": said(1, "रमेश"), "shop": said(1, "गुप्ता जनरल स्टोर")}


class Line:
    def __init__(self, db: DbSession, sessions: SessionFactory, sarvam: FakeSarvam) -> None:
        self.db, self.sarvam = db, sarvam
        models = LanguageModels(
            ACCOUNT,
            Spending(sessions, SpendCaps(10_000)),
            chat_model="sarvam-105b",
            decision_model="sarvam-prism",
            transport=sarvam.transport,
        )
        self.jobs = CallerJobs(sessions, models)

    def call(self, *lines: str, **changes: object) -> UUID:
        version = self.db.scalars(select(PlaybookVersion)).first()
        assert version
        call = save(self.db, new_call(version.id, playbook_spec=version.spec, **changes)).id
        for seq, line in enumerate(lines):
            speaker = Speaker.AGENT if line[0] == "A" else Speaker.CONTACT
            times = {"start_ms": seq * 3000, "end_ms": seq * 3000 + 2000}
            save(self.db, new_utterance(call, seq=seq, speaker=speaker, text=line[3:], **times))
        self.db.commit()
        return call

    def read(self, call: UUID, answer: Json | None = None) -> dict[Named, str]:
        self.sarvam.chat_answers = [answer] if answer else []
        with acting_for(BUSINESS_ID):
            asyncio.run(self.jobs.find(call))
        rows = self.db.scalars(select(SaidName).where(SaidName.call_id == call)).all()
        found = {row.kind: row.name for row in rows}
        self.db.rollback()
        return found


@pytest.fixture
def line(
    db: DbSession, session_factory: SessionFactory, sarvam: FakeSarvam, playbook: object
) -> Line:
    assert playbook
    return Line(db, session_factory, sarvam)


def test_a_said_name_stands_beside_the_number_until_staff_save_one(
    api: TestClient, manager: Headers, db: DbSession, line: Line
) -> None:
    caller = save(db, contact(name=None, phone_last4="0177"))
    tester = save(db, user()).id
    about: dict[str, dict[str, Any]] = {
        "number ending 0177": {"contact_id": caller.id},
        "hidden number": {},
        "browser test": {"source": CallSource.BROWSER, "tester_id": tester},
    }
    for beside, changes in about.items():
        call = line.call(ASKED, SAID, **changes)
        assert line.read(call, BOTH) == {Named.PERSON: "रमेश", Named.SHOP: "गुप्ता जनरल स्टोर"}
        shown = api.get(f"/api/v1/calls/{call}", headers=manager).json()["contact_name"]
        assert shown == f"रमेश, गुप्ता जनरल स्टोर ({beside})"
    found = api.get("/api/v1/calls", params={"q": "गुप्ता"}, headers=manager).json()["items"]
    assert len(found) == len(about)

    db.expire_all()
    assert caller.name is None
    caller.name = "Gupta General"
    db.commit()
    listed = api.get("/api/v1/calls", headers=manager).json()["items"]
    assert "Gupta General" in {item["contact_name"] for item in listed}


@pytest.mark.parametrize(
    "answer",
    [
        {"person": NOBODY, "shop": NOBODY},
        {"person": said(1, "सुरेश"), "shop": NOBODY},
        {"person": said(0, "क्रू"), "shop": NOBODY},
        {"person": said(9, "रमेश"), "shop": NOBODY},
        {"person": said(1, ""), "shop": NOBODY},
        {"person": said(1, "रमेश", "someone_else"), "shop": NOBODY},
        {"person": said(1, "स्टोर\nरमेश"), "shop": NOBODY},
    ],
    ids=[
        "none",
        "not said",
        "only the agent said it",
        "no such line",
        "empty",
        "someone else",
        "put together from pieces",
    ],
)
def test_only_what_the_caller_said_is_kept(line: Line, answer: Json) -> None:
    call = line.call("A: मैं क्रू का असिस्टेंट हूँ।", SAID)
    assert line.read(call, answer) == {}


@pytest.mark.parametrize("repeated", ["गुप्ता जनरल स्टोर", "गुप्ता"])
def test_a_shop_is_not_shown_as_a_person_too(line: Line, repeated: str) -> None:
    call = line.call(ASKED, SAID)
    answer = {"person": said(1, repeated), "shop": BOTH["shop"]}
    assert line.read(call, answer) == {Named.SHOP: "गुप्ता जनरल स्टोर"}


def test_a_saved_name_or_a_silent_caller_costs_nothing(db: DbSession, line: Line) -> None:
    named = save(db, contact(name="Asha Stores")).id
    for call in (line.call(ASKED, SAID, contact_id=named), line.call(ASKED)):
        assert line.read(call) == {}
    assert not line.sarvam.requests


def test_reading_twice_keeps_the_first_answer(line: Line) -> None:
    call = line.call(ASKED, SAID)
    first = line.read(call, BOTH)
    assert line.read(call, {"person": said(1, "रमेश"), "shop": NOBODY}) == first


def test_the_name_goes_with_the_words(db: DbSession, line: Line) -> None:
    call = line.call(ASKED, SAID)
    assert line.read(call, BOTH)
    db.execute(SaidName.metadata.tables["utterances"].delete())
    assert not db.scalars(select(SaidName)).all()
    assert not db.scalars(select(Job)).all()
