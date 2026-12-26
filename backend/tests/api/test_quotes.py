"""Search by meaning over what people said. The fake model knows two subjects: smell and price."""

import asyncio
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session as DbSession

from app.calls.jobs import EMBED
from app.calls.models import Call, CallState, Speaker
from app.contacts.models import Consent, ConsentPurpose
from app.core.config import SpendCaps
from app.core.deps import SessionFactory
from app.core.roles import Role
from app.core.tenancy import acting_for
from app.evidence.phones import HIDDEN
from app.jobs.models import Job, JobStatus
from app.jobs.queue import failed_jobs, has_open_jobs
from app.jobs.runner import run_next
from app.playbooks.models import Playbook, PlaybookVersion
from app.quotes.jobs import quote_jobs
from app.quotes.models import DIMENSIONS, IndexedExchange
from app.quotes.schemas import FoundQuote, QuoteQuery
from app.quotes.service import search_quotes
from app.sarvam.chat import LanguageModels
from app.sarvam.models import UsageEvent
from app.sarvam.usage import Spending
from tests.api.conftest import Headers
from tests.conftest import BUSINESS_ID
from tests.db.world import NOW, contact, new_call, new_utterance, save
from tests.fake_sarvam import ACCOUNT, FakeSarvam

QUOTES = "/api/v1/quotes"
Json = dict[str, Any]


def meaning(text: str) -> list[float]:
    smell, price = (word in text for word in ("खुशबू", "दाम"))
    return [0.8 if smell else 0.1, 0.8 if price else 0.1, *[0.0] * (DIMENSIONS - 2)]


class Archive:
    def __init__(self, db: DbSession, sessions: SessionFactory, sarvam: FakeSarvam) -> None:
        self.db, self.sessions, self.sarvam = db, sessions, sarvam
        sarvam.vector = meaning
        self.cap = 10_000
        self.playbook = save(db, Playbook(key="any", name="Any")).id
        version = PlaybookVersion(playbook_id=self.playbook, version=1, spec={})
        self.version = save(db, version).id

    def models(self) -> LanguageModels:
        return LanguageModels(
            ACCOUNT,
            Spending(self.sessions, SpendCaps(self.cap)),
            chat_model="sarvam-105b",
            decision_model="sarvam-prism",
            transport=self.sarvam.transport,
        )

    def call(self, *lines: str, **changes: object) -> UUID:
        """ "A:" is the agent and "C:" the contact."""
        defaults: Json = {"playbook_spec": {"name": "Any"}, "started_at": NOW}
        call = save(self.db, new_call(self.version, **defaults | changes)).id
        for seq, text in enumerate(lines):
            speaker = {"A": Speaker.AGENT, "C": Speaker.CONTACT}[text[0]]
            save(self.db, new_utterance(call, seq=seq, speaker=speaker, text=text[3:]))
        save(self.db, Job(kind=EMBED, subject_id=call))
        return call

    def index(self) -> None:
        self.db.commit()

        async def run_all() -> None:
            while await run_next(self.sessions, quote_jobs(self.sessions, self.models())):
                pass

        asyncio.run(run_all())
        self.db.expire_all()

    def search(self, q: str = "खुशबू", role: Role = Role.OWNER, **more: object) -> list[FoundQuote]:
        for_model = bool(more.pop("for_model", False))
        query = QuoteQuery.model_validate({"q": q, **more})
        with acting_for(BUSINESS_ID):
            return asyncio.run(
                search_quotes(self.sessions, self.models(), query, role, for_model=for_model)
            )

    def sent(self) -> list[str]:
        return [text for body in self.sarvam.sent("/embeddings") for text in body["input"]]


@pytest.fixture
def archive(db: DbSession, session_factory: SessionFactory, sarvam: FakeSarvam) -> Archive:
    return Archive(db, session_factory, sarvam)


def words(found: list[FoundQuote]) -> list[list[str]]:
    return [[line.text for line in quote.lines] for quote in found]


def test_the_nearest_exchange_comes_first_with_its_lines(archive: Archive) -> None:
    call = archive.call(
        "A: नमस्ते", "A: खुशबू कैसी थी?", "C: अच्छी", "C: थी", "A: और दाम?", "C: ज़्यादा है", "A: धन्यवाद"
    )
    archive.index()
    found = archive.search()
    assert words(found) == [
        ["नमस्ते", "खुशबू कैसी थी?", "अच्छी", "थी"],
        ["और दाम?", "ज़्यादा है"],
    ]
    assert words(archive.search("दाम"))[0] == ["और दाम?", "ज़्यादा है"]
    assert (found[0].call_id, found[0].playbook) == (call, "Any")
    assert len({line.utterance_id for line in found[0].lines}) == 4
    assert found[0].similarity > found[1].similarity


def test_each_text_says_what_it_is_for(archive: Archive) -> None:
    archive.call("A: दाम?", "C: ठीक")
    archive.index()
    archive.search("दाम")
    assert archive.sent() == ["title: none | text: दाम?\nठीक", "task: search result | query: दाम"]


def test_a_phone_number_never_reaches_a_model(archive: Archive) -> None:
    archive.call("A: नंबर?", "C: 98765", "C: 43210 पर खुशबू")
    archive.index()
    [plain] = archive.search("खुशबू 9876543210")
    assert not any("98765" in text or "43210" in text for text in archive.sent())
    assert plain.lines[1].text == "98765"
    [hidden] = archive.search(for_model=True)
    assert HIDDEN in " ".join(line.text for line in hidden.lines)
    assert "98765" not in str(hidden)


def test_filters_and_the_limit_apply(archive: Archive) -> None:
    other = archive.call("C: खुशबू", state=CallState.COMPLETED)
    for _ in range(10):
        archive.call("C: दाम", started_at=NOW.replace(day=20))
    archive.index()
    assert len(archive.search()) == 8
    assert len(archive.search(limit=3)) == 3
    assert [quote.call_id for quote in archive.search("दाम", date="2026-12-25")] == [other]
    assert archive.search(playbook=str(uuid4())) == []


def test_a_demo_visitor_finds_only_shared_calls(archive: Archive) -> None:
    db = archive.db
    person = save(db, contact()).id
    shared = archive.call("C: खुशबू 9876543210", contact_id=person, is_public_demo=True)
    archive.call("C: खुशबू")
    archive.index()
    assert archive.search(role=Role.DEMO) == []
    consent = Consent(
        contact_id=person, purpose=ConsentPurpose.PUBLIC_DEMO, method="form", granted_at=NOW
    )
    save(db, consent)
    db.commit()
    [found] = archive.search(role=Role.DEMO)
    assert found.call_id == shared
    assert "9876543210" not in str(found)


def test_vectors_of_another_model_are_not_compared(archive: Archive) -> None:
    archive.call("C: खुशबू")
    archive.index()
    archive.db.execute(update(IndexedExchange).values(model="older"))
    archive.db.commit()
    assert archive.search() == []


def test_a_call_is_indexed_and_paid_for_once(archive: Archive, db: DbSession) -> None:
    archive.call("C: खुशबू")
    archive.index()
    db.execute(update(Job).values(status="queued"))
    archive.index()
    assert len(archive.sent()) == 1
    [usage] = db.scalars(select(UsageEvent))
    assert (usage.model, usage.input_tokens, usage.cost_paise) == ("embeddinggemma-2", 100, 1)


@pytest.mark.parametrize("lines", [(), ("A: हैलो?", "A: कोई है?")])
def test_a_call_where_the_contact_said_nothing_costs_nothing(
    archive: Archive, db: DbSession, lines: tuple[str, ...]
) -> None:
    archive.call(*lines)
    archive.index()
    assert archive.sent() == []
    assert db.scalars(select(Job.status)).one() is JobStatus.DONE


def test_a_long_call_is_sent_in_parts_and_stays_in_order(archive: Archive, db: DbSession) -> None:
    archive.call(*(f"{'AC'[at % 2]}: {'दाम' if at == 119 else at}" for at in range(120)))
    archive.index()
    assert [len(body["input"]) for body in archive.sarvam.sent("/embeddings")] == [50, 10]
    last = db.scalars(select(IndexedExchange).order_by(IndexedExchange.first_seq.desc())).first()
    assert last is not None
    assert (last.last_seq, round(last.embedding[1], 3)) == (119, 0.8)


@pytest.mark.parametrize(
    "vector", [lambda _: [1.0] * 256, lambda _: ["x"] * DIMENSIONS, lambda _: []]
)
def test_a_vector_of_the_wrong_shape_is_a_failure(
    archive: Archive, db: DbSession, vector: Callable[[str], list[float]]
) -> None:
    archive.sarvam.vector = vector
    archive.call("C: खुशबू")
    archive.index()
    assert db.scalars(select(IndexedExchange)).all() == []
    assert db.scalars(select(Job.error)).one() == "sarvam_bad_reply"


def test_a_failed_index_is_no_problem_of_the_call(
    archive: Archive, db: DbSession, session_factory: SessionFactory
) -> None:
    """The day still becomes final, and nobody is asked to look at the call."""
    call = archive.call("C: खुशबू")
    db.commit()

    async def look() -> tuple[bool, int]:
        with acting_for(BUSINESS_ID):
            async with session_factory() as session:
                waiting = await has_open_jobs(session, [call])
                return waiting, len(await failed_jobs(session, [call]))

    assert asyncio.run(look()) == (False, 0)
    db.execute(update(Job).values(status="failed", error="spend_cap"))
    db.commit()
    assert asyncio.run(look()) == (False, 0)


def test_an_erased_call_is_not_indexed(archive: Archive, db: DbSession) -> None:
    call = archive.call("C: खुशबू", state=CallState.ENDED_EARLY)
    archive.index()
    assert archive.sent() == []
    assert db.get_one(Call, call).state is CallState.ENDED_EARLY


def test_staff_search_from_the_screen(
    app: FastAPI, api: TestClient, manager: Headers, archive: Archive
) -> None:
    archive.call("A: खुशबू?", "C: अच्छी")
    archive.index()
    app.state.language_models = archive.models()
    found = api.get(QUOTES, params={"q": "खुशबू"}, headers=manager)
    assert found.status_code == 200, found.text
    [item] = found.json()["items"]
    assert [line["text"] for line in item["lines"]] == ["खुशबू?", "अच्छी"]
    for bad in ({}, {"q": ""}, {"q": "x", "limit": 9}, {"q": "x" * 101}):
        assert api.get(QUOTES, params=bad, headers=manager).status_code == 422


def test_what_stops_a_search_is_said_plainly(
    app: FastAPI, api: TestClient, manager: Headers, archive: Archive
) -> None:
    def refusal() -> tuple[int, str]:
        answer = api.get(QUOTES, params={"q": "खुशबू"}, headers=manager)
        return answer.status_code, answer.json()["error"]["message"]

    assert refusal() == (503, "This needs the SARVAM settings listed in .env.example.")
    archive.cap = 0
    app.state.language_models = archive.models()
    status, message = refusal()
    assert (status, "spending limit" in message) == (503, True)
    archive.cap, archive.sarvam.errors = 10_000, {"/embeddings": 500}
    app.state.language_models = archive.models()
    status, message = refusal()
    assert (status, "Try again" in message) == (503, True)


def test_a_person_can_only_search_so_often(
    app: FastAPI, api: TestClient, manager: Headers, archive: Archive
) -> None:
    app.state.language_models = archive.models()
    answers = [api.get(QUOTES, params={"q": "x"}, headers=manager).status_code for _ in range(31)]
    assert (set(answers[:30]), answers[30]) == ({200}, 429)
