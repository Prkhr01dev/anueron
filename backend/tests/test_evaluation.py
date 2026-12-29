"""The evaluation report. Its calls and cards are made up here and never leave the test."""

import asyncio
import csv
import json
import subprocess
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
import yaml
from sqlalchemy import update
from sqlalchemy.orm import Session as DbSession

from app.actions.models import Decision, ProposalStatus
from app.calls.ending import FETCH_RECORDING
from app.calls.models import Call, CallState
from app.commerce.models import Order, StockMovement, StockReason
from app.commerce.schemas import ProductRow
from app.core.config import REPO_ROOT
from app.core.deps import SessionFactory
from app.core.schemas import IST
from app.core.tenancy import acting_for
from app.evaluation.__main__ import evaluate, main
from app.evaluation.inputs import Persona, Refused, Splits, read_inputs
from app.evaluation.report import PLANNED_HELD_OUT
from app.evaluation.saved import SavedCall
from app.evaluation.schemas import Metric
from app.evaluation.score import score
from app.evaluation.service import read_accuracy
from app.evidence.models import ReviewReason, ValueEvidence, ValueStatus
from app.jobs.models import Job, JobStatus
from app.playbooks.files import read_playbooks
from app.playbooks.models import Playbook, PlaybookVersion
from app.sarvam.models import UsageEvent
from tests.conftest import BUSINESS_ID
from tests.db.world import (
    build_world,
    decide,
    new_call,
    new_proposal,
    new_utterance,
    new_value,
    product,
    save,
)

NOON = datetime(2026, 12, 20, 12, tzinfo=IST)
POWDER, SOAP = "Washing powder 1 kg", "Soap bar"
CARD: Mapping[str, Any] = {
    "playbook": "order-desk",
    "facts": {
        "items": [
            {"product": POWDER, "quantity": 12, "unit": "packet"},
            {"product": SOAP, "quantity": 5, "unit": "packet"},
        ],
        "needed_by": {"in_days": 2},
        "deliver_to": None,
    },
}
SILENT: Mapping[str, Any] = {
    "playbook": "order-desk",
    "facts": {"items": None, "needed_by": None, "deliver_to": None},
}
FEEDBACK: Mapping[str, Any] = {
    "playbook": "product-feedback",
    "facts": {
        "cleaning_score": 4,
        "fragrance": "Too strong",
        "price": None,
        "complaint": "The smell stays on the hands",
        "callback_on": None,
    },
}


class Study:
    def __init__(self, db: DbSession, sessions: SessionFactory, folder: Path) -> None:
        self.db, self.sessions, self.folder = db, sessions, folder
        playbooks = read_playbooks(REPO_ROOT / "playbooks").values()
        self.specs = {spec.key: spec.model_dump(mode="json", by_alias=True) for spec in playbooks}
        playbook = save(db, Playbook(key="any", name="Any")).id
        self.version = save(db, PlaybookVersion(playbook_id=playbook, version=1, spec={})).id
        self.products = {
            name: str(save(db, product(name=name, unit="packet")).id) for name in (POWDER, SOAP)
        }
        self.calls: dict[str, UUID] = {}
        self.by_ear: dict[UUID, bool] = {}
        folder.mkdir()
        self.git("init", "--quiet")

    def git(self, *arguments: str) -> str:
        settings = ("user.name=Test", "user.email=test@example.test", "core.hooksPath=/dev/null")
        options = [part for setting in settings for part in ("-c", setting)]
        command = ["git", "-C", str(self.folder), *options, *arguments]
        done = subprocess.run(command, check=True, capture_output=True, text=True)  # noqa: S603
        return done.stdout

    def commit(self) -> None:
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message", "Change")

    def cards(self, held_out: Mapping[str, Any], tuning: Mapping[str, Any] | None = None) -> None:
        for name, card in {**held_out, **(tuning or {})}.items():
            self.write(f"personas/{name}.yaml", yaml.safe_dump(dict(card)))
        self.write("splits.json", {"held_out": list(held_out), "tuning": list(tuning or {})})
        self.commit()

    def write(self, name: str, content: object) -> None:
        path = self.folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content))

    def call(self, name: str, playbook: str = "order-desk", **changes: object) -> UUID:
        defaults: dict[str, object] = {
            "playbook_spec": self.specs[playbook],
            "started_at": NOON,
            "state": CallState.COMPLETED,
        }
        call = save(self.db, new_call(self.version, **defaults | changes)).id
        self.calls[name] = call
        return call

    def value(
        self, call: UUID, key: str, value: object, *, index: int = 0, verified: bool = True
    ) -> UUID:
        heard = save(self.db, new_utterance(call, seq=len(self.by_ear))).id
        answer = save(
            self.db,
            new_value(
                call,
                field_key=key,
                item_index=index,
                value=value,
                status=ValueStatus.NEEDS_REVIEW,
                review_reason=None if verified else ReviewReason.NOT_SURE,
            ),
        )
        evidence = ValueEvidence(field_value_id=answer.id, utterance_id=heard, call_id=call)
        save(self.db, evidence)
        if verified:
            answer.status, answer.confirmed_by_utterance_id = ValueStatus.VERIFIED, heard
        self.by_ear[answer.id] = True
        self.db.flush()
        return answer.id

    def lines(self, call: UUID, *lines: tuple[str, int], verified: bool = True) -> list[UUID]:
        return [
            self.value(
                call,
                "items",
                {
                    "name": "spoken sentinel",
                    "quantity": quantity,
                    "unit": "पैकेट",
                    "item_id": self.products[name],
                    "item": name,
                },
                index=index,
                verified=verified,
            )
            for index, (name, quantity) in enumerate(lines)
        ]

    def report(self) -> str:
        self.db.commit()
        self.write("calls.json", {name: str(call) for name, call in self.calls.items()})
        with acting_for(BUSINESS_ID):
            inputs = read_inputs(self.folder)
            return asyncio.run(evaluate(self.sessions, self.folder, inputs)).read_text()

    def refusal(self) -> str:
        with pytest.raises(Refused) as refused:
            self.report()
        assert not list(self.folder.glob("report.*"))
        return str(refused.value)


@pytest.fixture
def study(db: DbSession, session_factory: SessionFactory, tmp_path: Path) -> Study:
    return Study(db, session_factory, tmp_path / "eval")


def row(report: str, metric: str) -> str:
    """Of the first table, which is about all held-out calls."""
    return (
        next(line for line in report.splitlines() if line.startswith(f"| {metric}"))
        .split("|")[2]
        .strip()
    )


def errors(report: str) -> Sequence[str]:
    part = report.split("## Every error in the held-out calls\n\n")[1].split("\n\n")[0]
    return [line.removeprefix("- ") for line in part.splitlines()]


def test_a_perfect_call(study: Study) -> None:
    study.cards({"order-1": CARD})
    call = study.call("order-1")
    study.lines(call, (SOAP, 5), (POWDER, 12))
    study.value(call, "needed_by", "2026-12-22")
    fetched = Job(kind=FETCH_RECORDING, subject_id=call, status=JobStatus.DONE, last_run_at=NOON)
    save(study.db, fetched)
    ready = new_proposal(call, ProposalStatus.READY, created_at=NOON + timedelta(seconds=90))
    save(study.db, ready)
    save(study.db, UsageEvent(call_id=call, model="m-1", prompt_version="p.v1", cost_paise=1))
    study.write("by_ear.json", {str(value): True for value in study.by_ear})
    report = study.report()
    assert row(report, "Order line accuracy") == "100.0% (2 of 2)"
    assert row(report, "Coverage") == "100.0% (3 of 3)"
    assert row(report, "False values") == "0"
    assert row(report, "Evidence accuracy") == "100.0% (3 of 3)"
    assert row(report, "Processing time") == "90 s (1 calls)"
    assert row(report, "Unapproved changes") == "0"
    assert row(report, "Consultant accuracy").startswith("Not measured")
    assert errors(report) == ["None."]
    head = study.git("rev-parse", "HEAD").strip()
    for part in ("Simulated respondents", "`m-1` (p.v1)", head, "1 made, 1 listed"):
        assert part in report


def test_every_mistake_is_counted_and_listed(study: Study) -> None:
    study.cards({"order-1": CARD, "silent-1": SILENT, "feedback-1": FEEDBACK, "order-2": CARD})
    wrong = study.call("order-1")
    study.lines(wrong, (POWDER, 10), (SOAP, 5))
    study.value(wrong, "needed_by", "2026-12-23")
    silent = study.call("silent-1", state=CallState.ENDED_EARLY)
    study.lines(silent, (SOAP, 1))
    feedback = study.call("feedback-1", "product-feedback")
    study.value(feedback, "cleaning_score", 4, verified=False)
    study.value(feedback, "fragrance", "Too strong")
    study.value(feedback, "complaint", "private words sentinel")
    report = study.report()
    assert row(report, "Order line accuracy") == "33.3% (1 of 3)"
    # Five of the six things given: the score still waits for a person.
    assert row(report, "Coverage") == "83.3% (5 of 6)"
    assert row(report, "False values") == "1"
    assert row(report, "Evidence accuracy") == "Not measured: 0 of 6 clips were played"
    assert row(report, "Processing time") == "Not measured: no proposals"
    assert set(errors(report)) == {
        "order-1, items: expected 12 packet washing powder 1 kg, not found",
        "order-1, items: found 10 packet washing powder 1 kg (verified), not on the card",
        "order-1, needed by: expected 2026-12-22, verified 2026-12-23",
        "silent-1: the call ended as ended early",
        "silent-1, items: filled (verified), though not given",
        "feedback-1, cleaning score: given, but not verified (needs review: not sure)",
        "order-2: no call was made",
    }
    assert "sentinel" not in report


def test_a_value_not_heard_in_its_clip_is_an_error(study: Study) -> None:
    study.cards({"order-1": CARD})
    values = study.lines(study.call("order-1"), (POWDER, 12), (SOAP, 5))
    study.write("by_ear.json", {str(values[0]): True, str(values[1]): False})
    report = study.report()
    assert row(report, "Evidence accuracy") == "50.0% (1 of 2)"
    assert "order-1, items: a verified value is not heard in its clip" in errors(report)
    assert str(values[1]) not in report


def test_the_app_shows_exactly_what_the_report_says(study: Study) -> None:
    study.cards({"order-1": CARD, "order-2": CARD}, tuning={"order-3": CARD})
    study.lines(study.call("order-1"), (POWDER, 10), (SOAP, 5))
    study.lines(study.call("order-3"), (POWDER, 12), (SOAP, 5))
    report = study.report()
    shown = read_accuracy(study.folder)
    assert [each.title for each in shown.metrics] == [
        line.split(" | ")[0].removeprefix("| ")
        for line in report.split("## Held-out calls\n\n")[1].split("\n\n")[0].splitlines()[2:]
    ]
    assert len(shown.metrics) == len(Metric)
    for each in shown.metrics:
        assert row(report, each.title) == (each.measured or f"Not measured: {each.reason}")
    assert shown.calls is not None
    assert list(shown.calls.errors) == errors(report)
    assert (shown.calls.made, shown.calls.listed) == (1, 2)
    assert shown.calls.tuning is not None
    assert shown.calls.tuning.results[0].measured == "100.0% (2 of 2)"
    # Its own files are no change to the program.
    study.commit()
    assert "uncommitted" not in study.report()


@pytest.mark.parametrize(
    ("seconds", "shown", "is_met"), [(120, "120", True), (120.4, "121", False)]
)
def test_two_minutes_are_met_only_when_they_are(
    study: Study, seconds: float, shown: str, is_met: bool
) -> None:
    study.cards({"order-1": CARD})
    call = study.call("order-1")
    fetched = Job(kind=FETCH_RECORDING, subject_id=call, status=JobStatus.DONE, last_run_at=NOON)
    save(study.db, fetched)
    ready = NOON + timedelta(seconds=seconds)
    save(study.db, new_proposal(call, ProposalStatus.READY, created_at=ready))
    assert row(study.report(), "Processing time") == f"{shown} s (1 calls)"
    assert read_accuracy(study.folder).metrics[-1].is_met is is_met


def test_a_line_too_many_is_a_false_value(study: Study) -> None:
    study.cards({"order-1": CARD})
    study.lines(study.call("order-1"), (POWDER, 12), (SOAP, 5), (SOAP, 5))
    report = study.report()
    assert row(report, "False values") == "1"
    assert row(report, "Order line accuracy") == "66.6% (2 of 3)"


def test_tuning_calls_never_count_towards_the_result(study: Study) -> None:
    study.cards({"order-1": CARD}, tuning={"order-2": CARD})
    study.lines(study.call("order-1"), (POWDER, 1))
    study.lines(study.call("order-2"), (POWDER, 12), (SOAP, 5))
    report = study.report()
    assert row(report, "Order line accuracy") == "0.0% (0 of 1)"
    assert "prove nothing" in report


def test_an_approved_order_is_not_an_unapproved_change(study: Study) -> None:
    world = build_world(study.db)
    decide(study.db, world.call, world.owner, Decision.APPROVED)
    study.cards({"order-1": CARD})
    study.call("order-1")
    assert row(study.report(), "Unapproved changes") == "0"


def test_stock_that_a_person_typed_in_is_not_an_unapproved_change(study: Study) -> None:
    world = build_world(study.db)
    arrived = StockMovement(
        product_id=UUID(study.products[SOAP]),
        change=5,
        reason=StockReason.ADJUSTMENT,
        entered_by=world.owner,
    )
    save(study.db, arrived)
    study.cards({"order-1": CARD})
    study.call("order-1")
    assert row(study.report(), "Unapproved changes") == "0"


def test_an_order_and_stock_that_nobody_approved_are_counted(study: Study) -> None:
    study.cards({"order-1": CARD})
    study.call("order-1")
    # The foreign keys refuse such rows, so they are off here: the report must not rely on them.
    study.db.connection().exec_driver_sql("SET LOCAL session_replication_role = replica")
    save(study.db, Order(approval_id=uuid4()))
    taken = StockMovement(
        product_id=UUID(study.products[SOAP]),
        change=-5,
        reason=StockReason.ORDER,
        approval_id=uuid4(),
    )
    save(study.db, taken)
    assert row(study.report(), "Unapproved changes") == "2"


def test_without_any_files_nothing_is_reported(study: Study) -> None:
    assert study.refusal() == "splits.json is missing."


def test_before_the_first_call_the_report_says_that_nothing_was_measured(
    study: Study, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`make eval` itself, which then needs neither a database nor settings."""
    study.cards({"order-1": CARD, "order-2": CARD}, tuning={"order-3": CARD})
    monkeypatch.setattr("app.evaluation.__main__.load_settings", pytest.fail)
    monkeypatch.setattr("sys.argv", ["evaluation", "--directory", str(study.folder)])
    asyncio.run(main())
    assert "without any test call" in capsys.readouterr().out
    report = (study.folder / "report.md").read_text()
    shown = read_accuracy(study.folder)
    assert (len(shown.metrics), shown.calls) == (len(Metric), None)
    for each in shown.metrics:
        assert each.measured is None
        assert row(report, each.title) == f"Not measured: {each.reason}"
    assert "0 made, 2 listed, 20 planned" in report
    assert not (study.folder / "report.json").exists()


def test_a_measured_result_is_never_replaced_by_an_empty_one(study: Study) -> None:
    study.cards({"order-1": CARD})
    study.call("order-1")
    before = study.report()
    (study.folder / "calls.json").unlink()
    with pytest.raises(Refused, match=r"holds measured calls, but calls\.json is missing"):
        read_inputs(study.folder)
    assert (study.folder / "report.md").read_text() == before


def test_without_a_held_out_call_nothing_is_reported(study: Study) -> None:
    study.cards({"order-1": CARD}, tuning={"order-2": CARD})
    study.call("order-2")
    assert "no held-out call" in study.refusal()


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"state": CallState.PROCESSING}, "still being processed"),
        ({"erased_at": NOON}, "deleted"),
    ],
)
def test_a_call_that_cannot_be_measured_stops_the_report(
    study: Study, changes: dict[str, object], reason: str
) -> None:
    study.cards({"order-1": CARD})
    study.call("order-1")
    study.db.execute(update(Call).values(**changes))
    assert reason in study.refusal()


def test_an_unfinished_job_stops_the_report(study: Study) -> None:
    study.cards({"order-1": CARD})
    save(study.db, Job(kind="verify", subject_id=study.call("order-1")))
    assert "still being processed" in study.refusal()


def test_a_call_of_another_database_stops_the_report(study: Study) -> None:
    study.cards({"order-1": CARD})
    study.calls["order-1"] = uuid4()
    assert "not in this database" in study.refusal()


def test_the_held_out_list_is_frozen(study: Study) -> None:
    study.cards({"order-1": CARD, "order-2": CARD})
    study.call("order-1")
    study.cards({"order-1": CARD}, tuning={"order-2": CARD})
    assert "held-out list changed" in study.refusal()


def test_the_cards_must_be_committed(study: Study) -> None:
    study.cards({"order-1": CARD})
    study.call("order-1")
    study.write("personas/order-1.yaml", yaml.safe_dump(dict(SILENT)))
    assert "Commit" in study.refusal()
    study.commit()
    assert "**Cards edited after their first commit:** order-1" in study.report()


@pytest.mark.parametrize(
    ("card", "reason"),
    [
        ({**CARD, "facts": {"items": None}}, "or null, for each question"),
        ({**CARD, "facts": SILENT["facts"] | {"items": "powder"}}, "does not fit"),
        (FEEDBACK, "used the playbook"),
        ({"playbook": "order-desk"}, "facts"),
    ],
)
def test_a_card_that_does_not_fit_its_call_stops_the_report(
    study: Study, card: Mapping[str, Any], reason: str
) -> None:
    study.cards({"order-1": card})
    study.call("order-1")
    assert reason in study.refusal()


def test_a_choice_that_was_never_offered_stops_the_report(study: Study) -> None:
    facts = {**FEEDBACK["facts"], "fragrance": "Lovely"}
    study.cards({"feedback-1": {**FEEDBACK, "facts": facts}})
    study.call("feedback-1", "product-feedback")
    assert "does not fit" in study.refusal()


def test_two_personas_cannot_share_a_call(study: Study) -> None:
    study.cards({"order-1": CARD, "order-2": CARD})
    study.calls["order-2"] = study.call("order-1")
    assert "share a call" in study.refusal()


def test_a_refusal_keeps_the_last_report(study: Study) -> None:
    study.cards({"order-1": CARD})
    call = study.call("order-1")
    before = study.report()
    save(study.db, Job(kind="verify", subject_id=call))
    with pytest.raises(Refused):
        study.report()
    assert (study.folder / "report.md").read_text() == before
    assert read_accuracy(study.folder).calls is not None


def test_the_cards_of_the_project_fit_its_playbooks_and_products() -> None:
    """A card that does not fit would be found out only after somebody made its call."""
    folder = REPO_ROOT / "eval"
    splits = Splits.model_validate_json((folder / "splits.json").read_text())
    names = [*splits.tuning, *splits.held_out]
    assert (len(splits.tuning), len(splits.held_out)) == (10, PLANNED_HELD_OUT)
    assert sorted(names) == sorted(path.stem for path in (folder / "personas").glob("*.yaml"))
    with (folder / "products.csv").open() as file:
        rows = [ProductRow.model_validate(row) for row in csv.DictReader(file)]
    products = {row.name: row.unit for row in rows}
    specs = {spec.key: spec for spec in read_playbooks(REPO_ROOT / "playbooks").values()}
    for name in names:
        card = yaml.safe_load((folder / "personas" / f"{name}.yaml").read_text())
        persona = Persona.model_validate(card)
        call = SavedCall(specs[persona.playbook], CallState.COMPLETED, NOON.date(), [], {}, None)
        # Refuses a card that does not fit.
        assert score(name, persona, call).verified == []
        items = persona.facts.get("items")
        for line in items if isinstance(items, list) else []:
            assert products[line.product] == line.unit, name
