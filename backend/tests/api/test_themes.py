"""Themes in the daily summary: the model names answers by ID, and the server counts them."""

import asyncio
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session as DbSession

from app.calls.models import Call
from app.contacts.models import Consent, ConsentPurpose
from app.core.config import SpendCaps
from app.core.deps import SessionFactory
from app.core.roles import Role
from app.core.schemas import IST
from app.core.tenancy import acting_for
from app.evidence.models import FieldValue, ReviewReason, ValueEvidence, ValueStatus
from app.evidence.phones import HIDDEN
from app.jobs.models import Job, JobStatus
from app.jobs.runner import run_next
from app.playbooks.models import Playbook, PlaybookVersion
from app.playbooks.spec import PlaybookSpec
from app.privacy.repository import delete_words
from app.sarvam.chat import LanguageModels
from app.sarvam.usage import Spending
from app.themes.jobs import ThemeJobs
from app.themes.models import AnswerGrouping, GroupedAnswer, Theme
from app.themes.service import GROUP_ANSWERS, MAX_ANSWERS, PROMPT_VERSION, request_themes
from tests.api.conftest import Headers, SignIn
from tests.conftest import BUSINESS_ID
from tests.db.world import contact, new_call, new_utterance, new_value, save, user
from tests.fake_sarvam import ACCOUNT, FakeSarvam

DAY = date(2026, 12, 20)
NOON = datetime(2026, 12, 20, 12, tzinfo=IST)
MODEL = "sarvam-105b"
SMELL = ["खुशबू तेज़ है", "खुशबू बहुत तेज़", "महक तेज़ लगी"]
FIVE = [*SMELL, "डिब्बा टूटा था", "कुछ नहीं"]
Json = dict[str, Any]


def theme(label: str, *answers: int) -> Json:
    return {"label": label, "answers": [f"a{answer}" for answer in answers]}


class Survey:
    def __init__(self, db: DbSession, sessions: SessionFactory, sarvam: FakeSarvam) -> None:
        self.db, self.sessions, self.sarvam = db, sessions, sarvam
        self.cap = 10_000
        owner = save(db, user()).id
        self.playbook = save(db, Playbook(key="feedback", name="Feedback")).id
        self.spec: Json = {
            "key": "feedback",
            "name": "Feedback",
            "business_name": "Test",
            "direction": "both",
            "goal": "Learn",
            "languages": ["hi-IN"],
            "opening": "नमस्ते",
            "hand_over_when": ["Asked"],
            "fields": [
                {"key": "complaint", "type": "text", "ask": "कोई शिकायत?"},
                {"key": "callback_on", "type": "date", "ask": "किस दिन?"},
            ],
            "actions": [{"use": "request_callback", "from": "callback_on", "approve": "manager"}],
        }
        version = PlaybookVersion(
            playbook_id=self.playbook,
            version=1,
            spec=self.spec,
            published_at=NOON,
            published_by=owner,
        )
        self.version = save(db, version).id

    def answer(self, text: str, *, verified: bool = True, **changes: object) -> UUID:
        """The answer of one more call, as `verify` leaves it. Returns the call."""
        defaults: Json = {"playbook_spec": self.spec, "started_at": NOON}
        call = save(self.db, new_call(self.version, **defaults | changes)).id
        heard = save(self.db, new_utterance(call, text=text)).id
        value = save(
            self.db,
            new_value(call, field_key="complaint", value=text, status=ValueStatus.NEEDS_REVIEW),
        )
        save(self.db, ValueEvidence(field_value_id=value.id, utterance_id=heard, call_id=call))
        if verified:
            value.status, value.confirmed_by_utterance_id = ValueStatus.VERIFIED, heard
            value.review_reason = None
        else:
            value.review_reason = ReviewReason.NOT_CHECKED
        self.db.flush()
        return call

    def answers(self, texts: Sequence[str], **changes: object) -> list[UUID]:
        return [self.answer(text, **changes) for text in texts]  # type: ignore[arg-type]

    def request(self, call: UUID, model: str = MODEL) -> None:
        """What `verify` does at its end."""
        self.db.commit()

        async def ask() -> None:
            async with self.sessions() as session, session.begin():
                spec = PlaybookSpec.model_validate(self.spec)
                await request_themes(session, call, spec, DAY, model)

        with acting_for(BUSINESS_ID):
            asyncio.run(ask())
        self.db.expire_all()

    def group(self, *replies: Json) -> None:
        """Runs every job that is due."""
        self.sarvam.chat_answers = [{"themes": list(replies)}]
        models = LanguageModels(
            ACCOUNT,
            Spending(self.sessions, SpendCaps(self.cap)),
            chat_model=MODEL,
            decision_model="sarvam-prism",
            transport=self.sarvam.transport,
        )

        async def run_all() -> None:
            while await run_next(self.sessions, ThemeJobs(self.sessions, models).kinds):
                pass

        asyncio.run(run_all())
        self.db.expire_all()

    def job(self) -> Job:
        return self.db.scalars(select(Job).where(Job.kind == GROUP_ANSWERS)).one()

    def paid_requests(self) -> int:
        return self.sarvam.count("/chat/completions")


@pytest.fixture
def survey(db: DbSession, session_factory: SessionFactory, sarvam: FakeSarvam) -> Survey:
    return Survey(db, session_factory, sarvam)


def summary(api: TestClient, headers: Headers, **query: str) -> Json:
    response = api.get("/api/v1/summary", params={"date": str(DAY)} | query, headers=headers)
    assert response.status_code == 200, response.text
    body: Json = response.json()
    return body


def test_the_server_counts_what_the_model_grouped(
    survey: Survey, api: TestClient, manager: Headers
) -> None:
    calls = survey.answers(FIVE)
    survey.request(calls[-1])
    survey.group(theme("Smell is too strong", 1, 2, 3))
    [question] = summary(api, manager)["themes"]
    [found] = question["themes"]
    assert (found["label"], found["count"]) == ("Smell is too strong", 3)
    assert set(found["call_ids"]) == set(map(str, calls[:3]))
    assert (question["sample_size"], question["ungrouped_count"]) == (5, 2)
    assert (question["question"], question["not_read_count"]) == ("कोई शिकायत?", 0)
    saved = survey.db.scalars(select(AnswerGrouping)).one()
    assert (saved.prompt_version, saved.model) == (PROMPT_VERSION, MODEL)


def test_addresses_are_never_grouped_or_counted(
    survey: Survey, api: TestClient, manager: Headers
) -> None:
    survey.spec["fields"][0]["type"] = "address"
    calls = survey.answers([f"House {number}, Neem Lane" for number in range(5)])
    survey.request(calls[-1])
    assert survey.db.scalar(select(func.count()).select_from(Job)) == 0
    shown = summary(api, manager)
    assert shown["findings"] == []
    assert "Neem" not in str(shown)


def test_the_most_common_theme_comes_first(
    survey: Survey, api: TestClient, manager: Headers
) -> None:
    survey.request(survey.answers(FIVE)[-1])
    survey.group(theme("Box was broken", 4, 5), theme("Smell is too strong", 1, 2, 3))
    [question] = summary(api, manager)["themes"]
    assert [found["count"] for found in question["themes"]] == [3, 2]


def test_four_answers_are_too_few(survey: Survey, api: TestClient, manager: Headers) -> None:
    calls = survey.answers(FIVE[:4])
    survey.answer("शायद", verified=False)
    survey.answer("कल की बात", started_at=NOON - timedelta(days=1))
    survey.request(calls[-1])
    survey.group()
    assert survey.paid_requests() == 0
    assert summary(api, manager)["themes"] == []


def test_a_day_is_a_day_in_india(survey: Survey) -> None:
    just_after_midnight = datetime(2026, 12, 20, 0, 5, tzinfo=IST)
    calls = survey.answers(FIVE, started_at=just_after_midnight)
    survey.request(calls[-1])
    assert survey.db.scalar(select(func.count()).select_from(GroupedAnswer)) == 5


@pytest.mark.parametrize(
    "reply",
    [
        [theme("Smell", 1, 99)],
        [theme("Smell", 1, 2), theme("Strong", 2, 3)],
        [theme("Smell", 1, 1)],
        [theme("Smell, 3 people", 1, 2)],
        [theme("Smell, ३ लोग", 1, 2)],
        [{"label": "Smell", "answers": ["a1", "a2"], "count": 2}],
        [theme("Refund at pay.example", 1, 2)],
        [theme("<b>Smell</b>", 1, 2)],
        [theme("Smell \u202egnorts oot", 1, 2)],
    ],
    ids=[
        "unknown",
        "in-two-themes",
        "twice",
        "digit",
        "hindi-digit",
        "own-count",
        "web-address",
        "markup",
        "hidden-character",
    ],
)
def test_a_wrong_reply_is_never_shown(
    survey: Survey, api: TestClient, manager: Headers, reply: list[Json]
) -> None:
    survey.request(survey.answers(FIVE)[-1])
    survey.group(*reply)
    assert summary(api, manager)["themes"] == []
    assert survey.db.scalars(select(Theme)).all() == []
    assert survey.job().status is not JobStatus.DONE


def test_one_answer_is_no_theme(survey: Survey, api: TestClient, manager: Headers) -> None:
    survey.request(survey.answers(FIVE)[-1])
    survey.group(theme("Box was broken", 4))
    [question] = summary(api, manager)["themes"]
    assert (question["themes"], question["ungrouped_count"]) == ([], 5)


def test_the_same_answers_are_paid_for_once(survey: Survey) -> None:
    calls = survey.answers(FIVE)
    for _ in range(2):
        survey.request(calls[-1])
        survey.group(theme("Smell", 1, 2))
    survey.db.execute(update(Job).values(status=JobStatus.QUEUED))
    survey.db.commit()
    survey.group(theme("Something else", 1, 2))
    assert survey.paid_requests() == 1
    assert survey.db.scalars(select(Theme.label)).all() == ["Smell"]


def test_later_answers_replace_the_grouping(
    survey: Survey, api: TestClient, manager: Headers
) -> None:
    survey.request(survey.answers(FIVE)[-1])
    survey.request(survey.answer("खुशबू तेज़"))
    survey.group(theme("Smell", 1, 2, 3, 6))
    assert survey.paid_requests() == 1  # The first was out of date before its turn.
    [question] = summary(api, manager)["themes"]
    assert (question["sample_size"], question["themes"][0]["count"]) == (6, 4)


def test_until_the_later_one_is_ready_the_earlier_says_what_it_lacks(
    survey: Survey, api: TestClient, manager: Headers
) -> None:
    survey.request(survey.answers(FIVE)[-1])
    survey.group(theme("Smell", 1, 2, 3))
    survey.request(survey.answer("खुशबू तेज़"))
    [question] = summary(api, manager)["themes"]
    assert (question["sample_size"], question["not_read_count"]) == (5, 1)


def test_only_the_newest_answers_are_sent(
    survey: Survey, api: TestClient, manager: Headers
) -> None:
    survey.request(survey.answers([f"बात {at}" for at in range(MAX_ANSWERS + 1)])[-1])
    survey.group(theme("Something", 1, 100))
    [sent] = survey.sarvam.sent("/chat/completions")
    assert '"बात 100"' in str(sent)
    assert '"बात 0"' not in str(sent)
    [question] = summary(api, manager)["themes"]
    assert (question["sample_size"], question["not_read_count"]) == (MAX_ANSWERS, 1)


def test_a_phone_number_is_not_sent(survey: Survey) -> None:
    survey.request(survey.answers([*SMELL, "ठीक", "98765 43210 पर फ़ोन करो"])[-1])
    survey.group()
    [sent] = survey.sarvam.sent("/chat/completions")
    assert "43210" not in str(sent)
    assert HIDDEN in str(sent)


@pytest.mark.parametrize("trouble", ["spending limit", "sarvam down"])
def test_a_failure_never_holds_the_summary_open(
    survey: Survey, api: TestClient, manager: Headers, trouble: str
) -> None:
    survey.request(survey.answers(FIVE)[-1])
    if trouble == "sarvam down":
        survey.sarvam.errors["/chat/completions"] = 503
    else:
        survey.cap = 0
    survey.group(theme("Smell", 1, 2))
    body = summary(api, manager)
    assert survey.job().status is JobStatus.QUEUED
    assert (body["themes"], body["waiting"]["calls"], body["status"]) == ([], [], "final")


def test_a_demo_visitor_sees_themes_only_of_shared_calls(
    survey: Survey, api: TestClient, sign_in: SignIn
) -> None:
    db = survey.db
    person = save(db, contact()).id
    consent = Consent(
        contact_id=person, purpose=ConsentPurpose.PUBLIC_DEMO, method="form", granted_at=NOON
    )
    save(db, consent)
    calls = survey.answers(FIVE, contact_id=person, is_public_demo=True)
    survey.request(calls[-1])
    survey.group(theme("Smell", 1, 2))
    demo = sign_in(Role.DEMO)
    assert len(summary(api, demo)["themes"]) == 1
    db.execute(update(Call).where(Call.id == calls[4]).values(is_public_demo=False))
    db.commit()
    assert summary(api, demo)["themes"] == []


def test_the_filter_by_playbook_applies(survey: Survey, api: TestClient, manager: Headers) -> None:
    other = save(survey.db, Playbook(key="other", name="Other")).id
    survey.request(survey.answers(FIVE)[-1])
    survey.group(theme("Smell", 1, 2))
    assert len(summary(api, manager, playbook=str(survey.playbook))["themes"]) == 1
    assert summary(api, manager, playbook=str(other))["themes"] == []


def test_deleting_one_persons_words_deletes_the_labels_made_from_them(
    survey: Survey, session_factory: SessionFactory
) -> None:
    calls = survey.answers(FIVE)
    survey.request(calls[-1])
    survey.group(theme("Smell", 1, 2))

    async def erase() -> None:
        async with session_factory() as session, session.begin():
            await delete_words(session, [calls[0]])

    with acting_for(BUSINESS_ID):
        asyncio.run(erase())
    for table in (AnswerGrouping, GroupedAnswer, Theme):
        assert survey.db.scalar(select(func.count()).select_from(table)) == 0
    assert survey.db.scalar(select(func.count()).select_from(FieldValue)) == 4
