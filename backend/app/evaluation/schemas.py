"""What was measured, in the shape that `report.json` keeps and both the report and the app show.

It never holds a quote, a person or the ID of a saved row.
"""

from collections.abc import Mapping
from datetime import date
from enum import StrEnum
from typing import Annotated, Self

from pydantic import Field, NonNegativeInt, model_validator

from app.core.schemas import Schema
from app.evaluation.inputs import PersonaId
from app.playbooks.spec import PlaybookKey


class Metric(StrEnum):
    """PRD section 10, in its order."""

    ORDER_LINES = "order_lines"
    COVERAGE = "coverage"
    FALSE_VALUES = "false_values"
    EVIDENCE = "evidence"
    UNAPPROVED = "unapproved"
    CONSULTANT = "consultant"
    PROCESSING_TIME = "processing_time"


class About(Schema):
    title: str
    target: str
    meaning: str


ABOUT: Mapping[Metric, About] = {
    Metric.ORDER_LINES: About(
        title="Order line accuracy",
        target="≥ 95%",
        meaning="Verified order lines whose product, quantity and unit all match the card.",
    ),
    Metric.COVERAGE: About(
        title="Coverage",
        target="≥ 80%",
        meaning="Verified values among those the person was told to give. Each product is one "
        "value. A wrong value counts here, and is listed as an error.",
    ),
    Metric.FALSE_VALUES: About(
        title="False values",
        target="0",
        meaning="Anything filled in where the person gave nothing, even if it still waits for "
        "someone to check it.",
    ),
    Metric.EVIDENCE: About(
        title="Evidence accuracy",
        target="≥ 95%",
        meaning="Sound clips in which a person heard the claimed value. Counted only when the "
        "clip of every verified value was played.",
    ),
    Metric.UNAPPROVED: About(
        title="Unapproved changes",
        target="0",
        meaning="Orders and stock movements without an approval, in the whole business that "
        "made the test calls.",
    ),
    Metric.CONSULTANT: About(
        title="Consultant accuracy",
        target="≥ 18 of 20",
        meaning="Right replies of the assistant to 20 fixed questions about a made-up shop, each "
        "asked once. Right means that every expected figure or name stands in the reply. Five "
        "have no answer in the records, and only saying so is right. A wrong sentence beside a "
        "right figure is not noticed.",
    ),
    Metric.PROCESSING_TIME: About(
        title="Processing time, median",
        target="≤ 2 min",
        meaning="From the saved recording to the first proposal. Calls without a proposal have "
        "none.",
    ),
}
# The other one is measured without a call.
OF_CALLS = tuple(metric for metric in Metric if metric is not Metric.CONSULTANT)
# These cannot be counted for some of the calls only.
OF_SOME_CALLS = tuple(metric for metric in OF_CALLS if metric is not Metric.UNAPPROVED)


class Result(Schema):
    metric: Metric
    measured: str | None
    is_met: bool | None
    reason: str | None = None
    """Why nothing was measured."""

    @model_validator(mode="after")
    def _measured_or_not(self) -> Self:
        if len({self.measured is None, self.is_met is None, self.reason is not None}) > 1:
            raise ValueError("give either measured and is_met, or reason")
        return self


class PlaybookResults(Schema):
    playbook: PlaybookKey
    results: tuple[Result, ...]


class TuningResults(Schema):
    made: NonNegativeInt
    listed: NonNegativeInt
    results: tuple[Result, ...]
    errors: tuple[str, ...]


class ModelVersion(Schema):
    model: str
    prompt: str


class CallResults(Schema):
    """Everything that `make eval` measured. Only whole: a part would be no honest report."""

    commit: str
    has_uncommitted_changes: bool
    made: Annotated[int, Field(ge=1)]
    listed: Annotated[int, Field(ge=1)]
    planned: Annotated[int, Field(ge=1)]
    versions: tuple[ModelVersion, ...]
    changed_cards: tuple[PersonaId, ...]
    """Held-out cards that were edited after they were first committed."""
    results: tuple[Result, ...]
    """Of all held-out calls."""
    playbooks: tuple[PlaybookResults, ...]
    errors: tuple[str, ...]
    tuning: TuningResults | None

    @model_validator(mode="after")
    def _has_every_metric(self) -> Self:
        parts = [each.results for each in self.playbooks]
        parts += [self.tuning.results] if self.tuning else []
        if _metrics(self.results) != OF_CALLS or any(
            _metrics(part) != OF_SOME_CALLS for part in parts
        ):
            raise ValueError("a metric is missing or not in its place")
        return self


def _metrics(results: tuple[Result, ...]) -> tuple[Metric, ...]:
    return tuple(each.metric for each in results)


class WrongReply(Schema):
    id: str
    question: str
    wanted: str
    reply: str | None


class Measured(Schema):
    right: int
    total: int
    errors: tuple[WrongReply, ...]
    model: str
    prompts: tuple[str, ...]
    asked_on: date
    commit: str
    cost_paise: int


class ConsultantRound(Schema):
    number: int
    measured: Measured | None
    reason: str | None
    """Why nothing was measured."""


class MetricResult(About):
    metric: Metric
    measured: str | None
    """Null when it was not measured."""
    is_met: bool | None
    reason: str | None


class Accuracy(Schema):
    """The whole report. `report.md` and the page in the app are two views of it."""

    metrics: tuple[MetricResult, ...]
    calls: CallResults | None
    """Null until `make eval` measured the test calls."""
    is_calls_file_broken: bool
    """There is a result, but it cannot be read. Never the same as not measured."""
    rounds: tuple[ConsultantRound, ...]
    """Newest first. Only the first one counts: the older ones were used to improve."""
