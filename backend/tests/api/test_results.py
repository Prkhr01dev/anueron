import asyncio
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, update
from sqlalchemy.orm import Session as DbSession

from app.actions.models import Decision, ProposalStatus
from app.calls.models import Call, CallSource, CallState, Utterance
from app.calls.selection import EXCLUSIVE, CallOutcome, CallSelection
from app.contacts.models import Consent, ConsentPurpose
from app.core.deps import SessionFactory
from app.core.errors import InvalidInput
from app.core.roles import Role
from app.core.schemas import IST
from app.core.tenancy import acting_for
from app.evidence.models import FieldValue, ReviewReason, ValueEvidence, ValueStatus
from app.jobs.models import Job, JobStatus
from app.notifications.models import Notification, NotificationStatus
from app.playbooks.models import Playbook, PlaybookVersion
from app.results.metrics import (
    Aggregate,
    Group,
    Measure,
    MetricQuery,
    load_catalogue,
    measure,
)
from tests.api.conftest import Headers, SignIn
from tests.conftest import BUSINESS_ID
from tests.db.world import (
    contact,
    new_approval,
    new_call,
    new_proposal,
    new_utterance,
    new_value,
    save,
    user,
)

SUMMARY, RESULTS, CALLS = "/api/v1/summary", "/api/v1/results", "/api/v1/calls"
DAY = date(2026, 12, 20)
NOON = datetime(2026, 12, 20, 12, tzinfo=IST)
LABEL = "Simulated respondents"
SCORE = {"key": "score", "type": "number", "ask": "1 से 5?", "min": 1, "max": 5}
PRICE = {"key": "price", "type": "choice", "ask": "दाम?", "options": ["कम", "ठीक", "ज़्यादा"]}
COMPLAINT = {"key": "complaint", "type": "text", "ask": "कोई शिकायत?"}
CALLBACK = {"key": "callback_on", "type": "date", "ask": "किस दिन?"}
VERIFIED, REVIEW = ValueStatus.VERIFIED, ValueStatus.NEEDS_REVIEW
Json = dict[str, Any]
Get = Callable[..., Json]


class Shop:
    """One business's saved calls, written as the pipeline would leave them."""

    def __init__(self, db: DbSession) -> None:
        self.db = db
        self.owner = save(db, user()).id
        self.playbook, self.version, self.spec = self.new_playbook("feedback")

    def new_playbook(self, key: str) -> tuple[UUID, UUID, Json]:
        playbook = save(self.db, Playbook(key=key, name=key.title())).id
        return playbook, *self.publish(playbook, 1, [SCORE, PRICE, COMPLAINT], key)

    def publish(
        self, playbook: UUID, number: int, fields: Sequence[Json], key: str = "feedback"
    ) -> tuple[UUID, Json]:
        spec: Json = {
            "key": key,
            "name": key.title(),
            "business_name": "Test",
            "direction": "both",
            "goal": "Learn",
            "languages": ["hi-IN"],
            "opening": "नमस्ते",
            "hand_over_when": ["Asked"],
            "fields": [*fields, CALLBACK],
            "actions": [{"use": "request_callback", "from": "callback_on", "approve": "manager"}],
        }
        version = PlaybookVersion(
            playbook_id=playbook,
            version=number,
            spec=spec,
            published_at=NOON,
            published_by=self.owner,
        )
        return save(self.db, version).id, spec

    def call(self, state: CallState = CallState.COMPLETED, **changes: object) -> UUID:
        defaults: Json = {"playbook_spec": self.spec, "started_at": NOON, "state": state}
        return save(self.db, new_call(self.version, **defaults | changes)).id

    def said(
        self, value: object, key: str = "score", *, call: UUID | None = None, **changes: object
    ) -> FieldValue:
        """A verified answer with its evidence, in a call of its own unless one is given."""
        call = call or self.call()
        status = changes.pop("status", VERIFIED)
        answer = save(
            self.db, new_value(call, field_key=key, value=value, status=REVIEW, **changes)
        )
        heard = save(self.db, new_utterance(call, seq=self.db.query(Utterance).count(), text="हाँ"))
        save(
            self.db,
            ValueEvidence(field_value_id=answer.id, utterance_id=heard.id, call_id=call),
        )
        if status is VERIFIED:
            answer.confirmed_by_utterance_id = heard.id
        answer.status = ValueStatus(str(status))
        self.db.flush()
        return answer


@pytest.fixture
def shop(db: DbSession) -> Shop:
    return Shop(db)


@pytest.fixture
def get(api: TestClient, manager: Headers, db: DbSession) -> Get:
    def read(path: str = SUMMARY, headers: Headers = manager, **query: object) -> Json:
        db.commit()
        params = {"date": str(DAY)} | {key: str(value) for key, value in query.items()}
        response = api.get(path, params=params, headers=headers)
        assert response.status_code == 200, response.text
        body: Json = response.json()
        return body

    return read


def ids(items: Sequence[Json], key: str = "id") -> set[str]:
    return {item[key] for item in items}


def finding(summary: Json, metric: str) -> Json:
    [result] = [item for item in summary["findings"] if item["metric"] == metric]
    return dict(result)


def test_each_dialled_state_has_exactly_one_outcome() -> None:
    states = [state for states in EXCLUSIVE.values() for state in states]
    assert sorted(states) == sorted(set(CallState) - {CallState.QUEUED, CallState.CANCELLED})


def test_every_count_opens_exactly_its_calls(shop: Shop, get: Get) -> None:
    for number, state in enumerate(CallState, start=1):
        for _ in range(number):
            shop.call(state)
    shop.call(CallState.IN_PROGRESS, interaction_id="answered")
    other, shop.version, shop.spec = shop.new_playbook("orders")
    shop.call()
    shop.call(started_at=NOON - timedelta(days=1))

    for query in ({}, {"playbook": shop.playbook}, {"playbook": other}):
        counts = get(**query)["calls"]
        parts = ("completed", "ended_early", "not_reached", "processing")
        assert counts["attempted"] == sum(counts[part] for part in parts)
        for outcome, count in counts.items():
            for path in (CALLS, RESULTS):
                listed = get(path, outcome=outcome, limit=100, **query)["items"]
                assert len(listed) == count, (path, outcome, query)
    # dialing 3, dial_unknown 4, in_progress 5 + 1, processing 6, completed 7, and so on
    assert get(playbook=shop.playbook)["calls"] == {
        "attempted": 43,
        "connected": 22,
        "completed": 7,
        "ended_early": 8,
        "not_reached": 9,
        "processing": 19,
    }


def test_a_day_runs_from_midnight_to_midnight_in_india(shop: Shop, get: Get) -> None:
    midnight = datetime(2026, 12, 19, 18, 30, tzinfo=UTC)
    second = timedelta(seconds=1)
    shop.call(started_at=midnight - second)
    first = shop.call(started_at=midnight)
    last = shop.call(
        started_at=midnight + timedelta(days=1) - second, ended_at=midnight + timedelta(days=1)
    )
    shop.call(started_at=midnight + timedelta(days=1))
    assert get()["calls"]["attempted"] == 2
    assert ids(get(CALLS)["items"]) == {str(first), str(last)}


def test_a_day_without_calls(shop: Shop, get: Get) -> None:
    shop.call(CallState.QUEUED, started_at=None)
    past = get()
    assert (past["status"], past["updated_at"], past["findings"]) == ("final", None, [])
    assert set(past["calls"].values()) == {0}
    assert past["waiting"] == {"calls": [], "proposals": [], "values": [], "messages": []}


def test_a_day_is_final_once_it_is_over_and_nothing_is_processing(shop: Shop, get: Get) -> None:
    call = shop.call(CallState.PROCESSING)
    summary = get()
    assert (summary["status"], summary["findings"]) == ("so_far", [])
    assert summary["calls"]["attempted"] == summary["calls"]["processing"] == 1
    shop.db.execute(update(Call).where(Call.id == call).values(state=CallState.COMPLETED))
    assert get()["status"] == "final"
    today = datetime.now(IST).date()
    assert get(date=today)["status"] == "so_far"


def _job(shop: Shop, call: UUID, status: JobStatus, kind: str = "extract") -> Job:
    leased_until = NOON if status is JobStatus.RUNNING else None
    error = "recording_not_ready" if status is JobStatus.FAILED else None
    job = Job(kind=kind, subject_id=call, status=status, leased_until=leased_until, error=error)
    return save(shop.db, job)


@pytest.mark.parametrize("status", [JobStatus.QUEUED, JobStatus.RUNNING])
def test_a_day_is_not_final_before_the_answers_are_read(
    shop: Shop, get: Get, status: JobStatus
) -> None:
    job = _job(shop, shop.call(), status)
    assert get()["status"] == "so_far"
    job.status, job.leased_until = JobStatus.DONE, None
    assert get()["status"] == "final"


def test_a_call_that_failed_for_good_waits_and_does_not_hold_the_day_open(
    shop: Shop, get: Get, api: TestClient, manager: Headers
) -> None:
    lost, unread = shop.call(CallState.PROCESSING), shop.call()
    _job(shop, lost, JobStatus.FAILED, "fetch_recording")
    _job(shop, unread, JobStatus.FAILED)
    yesterday = shop.call(started_at=NOON - timedelta(days=1))
    _job(shop, yesterday, JobStatus.FAILED)
    summary = get()
    assert (summary["status"], summary["calls"]["processing"]) == ("final", 1)
    waiting = summary["waiting"]["calls"]
    assert [(call["call_id"], call["outcome"], call["failed_job"]["kind"]) for call in waiting] == [
        (str(unread), "completed", "extract"),
        (str(lost), "processing", "fetch_recording"),
    ]
    assert {datetime.fromisoformat(call["started_at"]) for call in waiting} == {NOON}
    detail = api.get(f"{CALLS}/{lost}", headers=manager).json()
    assert waiting[1]["failed_job"] == detail["failed_job"]
    # One lost call says nothing about another that is still being worked on.
    shop.call(CallState.PROCESSING)
    assert get()["status"] == "so_far"


@pytest.mark.parametrize(
    ("reason", "pause"),
    [
        ("business_spend_cap", "spending_limit"),
        ("spend_cap", "spending_limit"),
        ("daily_spend_cap", "daily_limit"),
        ("sarvam_402", "no_credits"),
    ],
)
def test_a_call_that_waits_for_money_is_listed_and_holds_the_day_open(
    shop: Shop, get: Get, reason: str, pause: str
) -> None:
    paused = shop.call(CallState.PROCESSING)
    _job(shop, paused, JobStatus.QUEUED, "transcribe").error = reason
    # These wait too, but a person need not know: the call is complete without its search entry,
    # and a busy service is asked again soon.
    _job(shop, shop.call(), JobStatus.QUEUED, "embed").error = reason
    _job(shop, shop.call(), JobStatus.QUEUED).error = "sarvam_503"
    summary = get()
    assert summary["status"] == "so_far"
    [waiting] = summary["waiting"]["calls"]
    assert waiting["call_id"] == str(paused)
    assert (waiting["failed_job"], waiting["paused_by"]) == (None, pause)


def test_today_is_the_default(api: TestClient, manager: Headers) -> None:
    before = datetime.now(IST).date()
    shown = api.get(SUMMARY, headers=manager).json()["date"]
    assert before <= date.fromisoformat(shown) <= datetime.now(IST).date()


@pytest.mark.parametrize(
    ("query", "status"),
    [
        ({"date": "0001-01-01"}, 422),
        ({"date": "9999-12-31"}, 422),
        ({"date": "today"}, 422),
        ({"playbook": str(uuid4())}, 404),
    ],
)
def test_bad_questions_are_refused(
    api: TestClient, manager: Headers, query: Json, status: int
) -> None:
    assert api.get(SUMMARY, params=query, headers=manager).status_code == status


def test_four_answers_are_listed_and_five_are_averaged(shop: Shop, get: Get) -> None:
    given = [shop.said(score) for score in (5, 4, 4, 2)]
    few = finding(get(), "feedback.score.v1")
    assert (few["sample_size"], few["average"]) == (4, None)
    assert [answer["value"] for answer in few["answers"]] == [2, 4, 4, 5]
    assert few["answers"][-1]["call_id"] == str(given[0].call_id)
    [quote] = few["answers"][-1]["quotes"]
    assert quote == {
        "utterance_id": str(given[0].confirmed_by_utterance_id),
        "speaker": "contact",
        "text": "हाँ",
        "start_ms": 0,
        "end_ms": 900,
    }
    shop.said(3)
    shop.said(4)
    enough = finding(get(), "feedback.score.v1")
    assert (enough["sample_size"], enough["average"], len(enough["answers"])) == (6, 3.67, 5)
    assert len(enough["call_ids"]) == 6


def test_only_verified_values_of_the_right_type_count(shop: Shop, get: Get) -> None:
    shop.said(5)
    excluded = [
        shop.said(1, status=REVIEW),
        shop.said(None, status=ValueStatus.NOT_STATED),
        shop.said(None, status=ValueStatus.REFUSED),
        shop.said("four"),
    ]
    score = finding(get(), "feedback.score.v1")
    assert (score["sample_size"], score["excluded_count"]) == (1, 4)
    assert set(score["excluded_call_ids"]) == {str(value.call_id) for value in excluded}


def test_hindi_choices_are_counted(shop: Shop, get: Get) -> None:
    for said in ("ठीक", "ठीक", "ज़्यादा", "ज़्यादा"):
        shop.said(said, "price")
    shop.said("महँगा", "price")
    few = finding(get(), "feedback.price.v1")
    assert (few["choices"], few["excluded_count"]) == (None, 1)
    assert [answer["value"] for answer in few["answers"]] == ["ज़्यादा", "ज़्यादा", "ठीक", "ठीक"]
    last = shop.said("ठीक", "price")
    choices = finding(get(), "feedback.price.v1")["choices"]
    assert [(choice["option"], choice["count"]) for choice in choices] == [
        ("कम", 0),
        ("ठीक", 3),
        ("ज़्यादा", 2),
    ]
    assert str(last.call_id) in choices[1]["call_ids"]


def test_versions_that_ask_differently_are_never_mixed(shop: Shop, get: Get) -> None:
    shop.said(5)
    # Only the wording changed, so the answers still compare.
    shop.version, shop.spec = shop.publish(shop.playbook, 2, [SCORE | {"ask": "कितने अंक?"}])
    shop.said(4)
    shop.version, shop.spec = shop.publish(shop.playbook, 3, [SCORE | {"max": 10}])
    shop.said(10)
    shop.version, shop.spec = shop.publish(shop.playbook, 4, [PRICE | {"key": "score"}])
    shop.said("ठीक")
    summary = get()
    assert [
        (item["metric"], item["type"], item["sample_size"]) for item in summary["findings"]
    ] == [
        ("feedback.score.v4", "choice", 1),
        ("feedback.score.v3", "number", 1),
        ("feedback.score.v2", "number", 2),
    ]
    assert finding(summary, "feedback.score.v2")["question"] == "कितने अंक?"


def test_a_question_that_was_never_published_is_no_finding(shop: Shop, get: Get) -> None:
    """A test call keeps the draft it used, even if another draft is published later."""
    draft = shop.spec | {"fields": [SCORE | {"max": 3}]}
    shop.said(3, call=shop.call(playbook_spec=draft))
    summary = get()
    assert (summary["calls"]["attempted"], summary["findings"]) == (1, [])


def test_a_correction_after_the_day_updates_it_and_shows_when(shop: Shop, get: Get) -> None:
    first = shop.said(2, created_at=NOON)
    before = get()
    corrected_at = NOON + timedelta(days=2)
    # Verification runs again by replacing what it wrote.
    shop.db.execute(delete(FieldValue).where(FieldValue.id == first.id))
    shop.said(4, call=first.call_id, created_at=corrected_at)
    after = get()
    assert (before["status"], after["status"]) == ("final", "final")
    assert finding(before, "feedback.score.v1")["answers"][0]["value"] == 2
    assert finding(after, "feedback.score.v1")["answers"][0]["value"] == 4
    assert datetime.fromisoformat(before["updated_at"]) == NOON
    assert datetime.fromisoformat(after["updated_at"]) == corrected_at
    checked_at = corrected_at + timedelta(minutes=5)
    save(
        shop.db, Job(kind="verify", subject_id=first.call_id, status="done", last_run_at=checked_at)
    )
    assert datetime.fromisoformat(get()["updated_at"]) == checked_at


def test_what_waits_for_a_person(shop: Shop, get: Get) -> None:
    unclear = shop.said("शायद", "complaint", status=REVIEW)
    # The proposal is built on this value, so it is the proposal that waits.
    behind = shop.said("2026-12-28", "callback_on", status=REVIEW)
    open_proposal = save(
        shop.db,
        new_proposal(behind.call_id, ProposalStatus.NEEDS_REVIEW, action="request_callback"),
    )
    decided = save(shop.db, new_proposal(behind.call_id, ProposalStatus.APPROVED))
    approval = save(shop.db, new_approval(decided.id, Decision.APPROVED, shop.owner))
    messages = {
        status: save(
            shop.db,
            Notification(
                approval_id=approval.id,
                recipient_id=save(shop.db, contact()).id,
                template="order_confirmed",
                language="hi-IN",
                parameters=[],
                body="Confirmed",
                status=status,
                reason=reason,
            ),
        ).id
        for status, reason in {
            NotificationStatus.QUEUED: None,
            NotificationStatus.PREVIEW: None,
            NotificationStatus.FAILED: "rejected",
            NotificationStatus.UNKNOWN: "timeout",
        }.items()
    }
    save(
        shop.db,
        new_proposal(shop.call(started_at=NOON - timedelta(days=1)), ProposalStatus.READY),
    )
    waiting = get()["waiting"]
    assert ids(waiting["proposals"]) == {str(open_proposal.id)}
    items = [item for kind in waiting.values() for item in kind]
    assert {datetime.fromisoformat(item["started_at"]) for item in items} == {NOON}
    assert ids(waiting["values"]) == {str(unclear.id)}
    assert ids(waiting["messages"]) == {
        str(messages[NotificationStatus.FAILED]),
        str(messages[NotificationStatus.UNKNOWN]),
    }
    assert {message["proposal_id"] for message in waiting["messages"]} == {str(decided.id)}


def test_results_list_every_value_with_its_status_and_words(shop: Shop, get: Get) -> None:
    empty, call = shop.call(CallState.NOT_REACHED), shop.call()
    shop.call(CallState.CANCELLED)
    clear = shop.said(4, call=call)
    shop.said(None, "price", call=call, status=ValueStatus.REFUSED)
    page = get(RESULTS, limit=1)
    assert (page["respondents"], page["next_before"]) == (LABEL, str(call))
    [result] = page["items"]
    assert (result["playbook"], result["playbook_version"]) == ("Feedback", 1)
    assert result["outcome"] == "completed"
    score, price = result["values"]
    assert score | {"quotes": None} == {
        "id": str(clear.id),
        "field_key": "score",
        "question": "1 से 5?",
        "type": "number",
        "item_index": 0,
        "status": "verified",
        "review_reason": None,
        "value": 4,
        "quotes": None,
    }
    assert ids(score["quotes"], "utterance_id") == {str(clear.confirmed_by_utterance_id)}
    assert (price["status"], price["value"]) == ("refused", None)
    clear.status, clear.confirmed_by_utterance_id = REVIEW, None
    clear.review_reason = ReviewReason.UNCLEAR
    assert get(RESULTS)["items"][0]["values"][0]["review_reason"] == "unclear"
    rest = get(RESULTS, limit=1, before=page["next_before"])
    assert [(item["id"], item["values"]) for item in rest["items"]] == [(str(empty), [])]
    assert rest["next_before"] is None


def test_the_label_cannot_be_left_out(app: FastAPI, get: Get) -> None:
    schemas = app.openapi()["components"]["schemas"]
    for name in ("DailySummary", "ResultsPage"):
        assert "respondents" in schemas[name]["required"]
        assert schemas[name]["properties"]["respondents"]["const"] == LABEL
    assert get()["respondents"] == LABEL


def test_a_demo_visitor_sees_only_calls_shared_with_consent(
    shop: Shop, get: Get, sign_in: SignIn
) -> None:
    agreed, silent = save(shop.db, contact(name="Asha")).id, save(shop.db, contact()).id
    consent = save(
        shop.db,
        Consent(
            contact_id=agreed, purpose=ConsentPurpose.PUBLIC_DEMO, method="form", granted_at=NOON
        ),
    )
    shared = shop.call(contact_id=agreed, is_public_demo=True)
    tester = shop.call(is_public_demo=True, source=CallSource.BROWSER, tester_id=shop.owner)
    private = [
        shop.call(contact_id=agreed),
        shop.call(contact_id=silent, is_public_demo=True),
        shop.call(is_public_demo=True),
    ]
    for call in (shared, *private):
        shop.said(4, call=call)
        shop.said("?", "complaint", call=call, status=REVIEW)
        save(shop.db, new_proposal(call, ProposalStatus.READY))
        _job(shop, call, JobStatus.FAILED)

    demo = sign_in(Role.DEMO)
    summary, listed = get(headers=demo), get(RESULTS, headers=demo)
    assert ids(listed["items"]) == {str(shared), str(tester)}
    assert summary["calls"]["attempted"] == 2
    assert summary["findings"][0]["call_ids"] == [str(shared)]
    for waiting in ("calls", "proposals", "values"):
        assert ids(summary["waiting"][waiting], "call_id") == {str(shared)}
    assert "Asha" not in str(listed) + str(summary)
    assert "phone" not in str(listed) + str(summary)

    consent.withdrawn_at = NOON + timedelta(days=1)
    assert ids(get(RESULTS, headers=demo)["items"]) == {str(tester)}
    assert get()["calls"]["attempted"] == 5


def test_a_demo_visitor_never_reads_a_phone_number(shop: Shop, get: Get, sign_in: SignIn) -> None:
    number = "00000 00000"
    call = shop.call(is_public_demo=True, source=CallSource.BROWSER, tester_id=shop.owner)
    shop.said(4, call=call)
    shop.said(f"Call me on {number}", "complaint", call=call)
    shop.db.execute(update(Utterance).values(text=f"चार, मेरा नंबर {number}"))
    demo = sign_in(Role.DEMO)
    for path in (SUMMARY, RESULTS):
        shown = str(get(path, headers=demo))
        assert "चार" in shown
        assert number not in shown
        assert number in str(get(path))


async def _measure(sessions: SessionFactory, query: MetricQuery) -> Measure:
    with acting_for(BUSINESS_ID):
        async with sessions() as session:
            return await measure(session, await load_catalogue(session), query, Role.OWNER)


@pytest.mark.parametrize(
    "query",
    [
        MetricQuery("feedback.score.v1'; DROP TABLE calls --"),
        MetricQuery("feedback.complaint.v1"),
        MetricQuery("calls", Aggregate.AVERAGE),
        MetricQuery("feedback.price.v1", Aggregate.AVERAGE),
        MetricQuery("feedback.score.v1", group=Group.ANSWER),
    ],
)
def test_a_metric_outside_the_fixed_lists_is_refused(
    shop: Shop, session_factory: SessionFactory, query: MetricQuery
) -> None:
    shop.db.commit()
    with pytest.raises(InvalidInput):
        asyncio.run(_measure(session_factory, query))


def test_an_outcome_filter_applies_to_answers(shop: Shop, session_factory: SessionFactory) -> None:
    shop.said(1)
    early = shop.said(5, call=shop.call(CallState.ENDED_EARLY))
    shop.db.commit()
    filters = CallSelection(outcome=CallOutcome.ENDED_EARLY)
    result = asyncio.run(
        _measure(session_factory, MetricQuery("feedback.score.v1", filters=filters))
    )
    assert (result.value, result.sample_size, result.excluded_count) == (1, 1, 0)
    assert [(source.id, source.call_id) for source in result.sources] == [(early.id, early.call_id)]


def test_findings_of_a_period_are_those_of_its_days(
    shop: Shop, get: Get, api: TestClient, manager: Headers
) -> None:
    for score in (1, 2, 3, 4, 5):
        shop.said(score)
    shop.said(5, call=shop.call(started_at=NOON - timedelta(days=1)))
    shop.said(1, call=shop.call(started_at=NOON - timedelta(days=2)))
    shop.said("कम", "price")

    def over(first: date) -> list[Json]:
        period = {"from": str(first), "to": str(DAY)}
        found = api.get("/api/v1/analytics/findings", params=period, headers=manager).json()
        assert found["respondents"] == LABEL
        items: list[Json] = found["items"]
        return items

    in_summary = {item["metric"]: item for item in get()["findings"]}
    assert {item["metric"]: item for item in over(DAY)} == in_summary
    scores, price = over(DAY - timedelta(days=1))
    assert (scores["sample_size"], scores["average"]) == (6, 3.33)
    # One answer is shown as it is, without a share.
    assert (price["sample_size"], price["choices"], len(price["answers"])) == (1, None, 1)
