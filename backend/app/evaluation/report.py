"""Turns the counts into results, once, and writes them as Markdown.

They have no name of a person, no words from a call, no phone number and no ID of a saved row.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import ceil
from statistics import median

from app.evaluation.inputs import Inputs
from app.evaluation.schemas import (
    ABOUT,
    OF_CALLS,
    OF_SOME_CALLS,
    About,
    Accuracy,
    CallResults,
    ConsultantRound,
    Metric,
    MetricResult,
    ModelVersion,
    PlaybookResults,
    Result,
    TuningResults,
)
from app.evaluation.score import Score
from app.results.service import RESPONDENTS

# PRD section 10.
PLANNED_HELD_OUT = 20
CONSULTANT_TARGET = 18
LONGEST_SECONDS = 120
NO_CALLS = "the test calls were not measured"
BROKEN = "the saved results cannot be read"


@dataclass(frozen=True)
class Compared:
    """Each call next to its card."""

    inputs: Inputs
    scores: Mapping[str, Score]
    """By persona."""
    playbooks: Mapping[str, str]
    """The playbook of each persona."""
    unapproved_changes: int
    versions: Sequence[tuple[str, str]]


def summarise(compared: Compared) -> CallResults:
    inputs, playbooks = compared.inputs, compared.playbooks
    held_out, tuning = inputs.splits.held_out, inputs.splits.tuning
    return CallResults(
        commit=inputs.commit,
        has_uncommitted_changes=inputs.uncommitted,
        made=_made(inputs, held_out),
        listed=len(held_out),
        planned=PLANNED_HELD_OUT,
        versions=tuple(ModelVersion(model=model, prompt=p) for model, p in compared.versions),
        changed_cards=tuple(inputs.changed_cards),
        results=_results(compared, held_out, OF_CALLS),
        playbooks=tuple(
            PlaybookResults(
                playbook=playbook,
                results=_results(
                    compared, [each for each in held_out if playbooks[each] == playbook]
                ),
            )
            for playbook in sorted({playbooks[persona] for persona in held_out})
        ),
        errors=_errors(compared, held_out),
        tuning=TuningResults(
            made=_made(inputs, tuning),
            listed=len(tuning),
            results=_results(compared, tuning),
            errors=_errors(compared, tuning),
        )
        if tuning
        else None,
    )


def combine(
    calls: CallResults | None, rounds: tuple[ConsultantRound, ...], *, is_broken: bool = False
) -> Accuracy:
    """Every metric of the PRD, also those that nobody measured."""
    found = {each.metric: each for each in calls.results} if calls else {}
    found[Metric.CONSULTANT] = _consultant(rounds[0])
    without = BROKEN if is_broken else NO_CALLS
    return Accuracy(
        metrics=tuple(
            _detail(ABOUT[metric], found.get(metric) or _missing(metric, without))
            for metric in Metric
        ),
        calls=calls,
        is_calls_file_broken=is_broken,
        rounds=rounds,
    )


def _detail(about: About, result: Result) -> MetricResult:
    return MetricResult(**about.model_dump(), **result.model_dump())


def _made(inputs: Inputs, personas: Sequence[str]) -> int:
    return sum(persona in inputs.calls for persona in personas)


def _results(
    compared: Compared, personas: Sequence[str], metrics: Sequence[Metric] = OF_SOME_CALLS
) -> tuple[Result, ...]:
    total = sum((compared.scores[persona] for persona in personas), Score())
    found = {
        Metric.ORDER_LINES: _share(
            Metric.ORDER_LINES, total.right_lines, total.lines, 95, "no order line was verified"
        ),
        Metric.COVERAGE: _share(
            Metric.COVERAGE, total.found, total.given, 80, "no value was given"
        ),
        Metric.FALSE_VALUES: _none_wanted(Metric.FALSE_VALUES, total.invented),
        Metric.EVIDENCE: _evidence(compared, total),
        Metric.UNAPPROVED: _none_wanted(Metric.UNAPPROVED, compared.unapproved_changes),
        Metric.PROCESSING_TIME: _time(total.seconds),
    }
    return tuple(found[metric] for metric in metrics)


def _missing(metric: Metric, reason: str) -> Result:
    return Result(metric=metric, measured=None, is_met=None, reason=reason)


def _share(metric: Metric, part: int, whole: int, target: int, empty: str) -> Result:
    if not whole:
        return _missing(metric, empty)
    # Rounded down, so 94.96% never looks like the target of 95%.
    text = f"{part * 1000 // whole / 10}% ({part} of {whole})"
    return Result(metric=metric, measured=text, is_met=part * 100 >= target * whole)


def _none_wanted(metric: Metric, count: int) -> Result:
    return Result(metric=metric, measured=str(count), is_met=count == 0)


def _evidence(compared: Compared, total: Score) -> Result:
    by_ear = compared.inputs.by_ear
    played = [by_ear[value] for value, _ in total.verified if value in by_ear]
    if len(played) < len(total.verified):
        reason = f"{len(played)} of {len(total.verified)} clips were played"
        return _missing(Metric.EVIDENCE, reason)
    return _share(Metric.EVIDENCE, sum(played), len(played), 95, "no value was verified")


def _time(seconds: Sequence[float]) -> Result:
    if not seconds:
        return _missing(Metric.PROCESSING_TIME, "no proposals")
    middle = median(seconds)
    # Rounded up, so 120.4 seconds never look like the target of 2 minutes.
    text = f"{ceil(middle)} s ({len(seconds)} calls)"
    return Result(metric=Metric.PROCESSING_TIME, measured=text, is_met=middle <= LONGEST_SECONDS)


def _consultant(newest: ConsultantRound) -> Result:
    if newest.measured is None:
        return _missing(Metric.CONSULTANT, newest.reason or "")
    right, total = newest.measured.right, newest.measured.total
    return Result(
        metric=Metric.CONSULTANT,
        measured=f"{right} of {total}",
        is_met=right >= CONSULTANT_TARGET,
    )


def _errors(compared: Compared, personas: Sequence[str]) -> tuple[str, ...]:
    scores = [compared.scores[persona] for persona in personas]
    found = [error for score in scores for error in score.errors]
    found += [
        f"{where}: a verified value is not heard in its clip"
        for score in scores
        for value, where in score.verified
        if compared.inputs.by_ear.get(value) is False
    ]
    return tuple(found)


def write(accuracy: Accuracy) -> str:
    calls = accuracy.calls
    if calls is None:
        raise ValueError("a report needs measured calls")
    parts = [
        "# Evaluation",
        f"**{RESPONDENTS}.** People we know played shopkeepers and customers from persona cards. "
        "These figures show how well Anueron works, and nothing about real demand.",
        _made_at(calls.commit, is_dirty=calls.has_uncommitted_changes),
        f"- Held-out calls: {calls.made} made, {calls.listed} listed, {calls.planned} planned",
        "- Models and prompts: "
        + (", ".join(f"`{each.model}` ({each.prompt})" for each in calls.versions) or "none"),
    ]
    if calls.changed_cards:
        parts.append(_changed(calls.changed_cards))
    parts += ["", "## Held-out calls", "", *_table(accuracy.metrics)]
    for each in calls.playbooks:
        parts += ["", f"### {each.playbook}", "", *_table(_details(each.results))]
    parts += ["", "## Every error in the held-out calls", "", *_list(calls.errors)]
    if calls.tuning:
        parts += [
            "",
            "## Tuning calls",
            "",
            "Used while building, so these figures prove nothing.",
            "",
            *_table(_details(calls.tuning.results)),
            "",
            *_list(calls.tuning.errors),
        ]
    return "\n".join([*parts, *_ending(accuracy)]) + "\n"


def write_without_calls(accuracy: Accuracy, inputs: Inputs) -> str:
    """Before the first test call: every metric is there, and says that it was not measured."""
    held_out, tuning = inputs.splits.held_out, inputs.splits.tuning
    parts = [
        "# Evaluation",
        f"**No test call was measured yet.** They will be calls with {RESPONDENTS.lower()}: people "
        "we know, who play shopkeepers and customers from persona cards.",
        _made_at(inputs.commit, is_dirty=inputs.uncommitted),
        f"- Held-out calls: 0 made, {len(held_out)} listed, {PLANNED_HELD_OUT} planned",
        f"- Tuning calls: 0 made, {len(tuning)} listed",
    ]
    if inputs.changed_cards:
        parts.append(_changed(inputs.changed_cards))
    parts += ["", "## Held-out calls", "", *_table(accuracy.metrics)]
    return "\n".join([*parts, *_ending(accuracy)]) + "\n"


def _made_at(commit: str, *, is_dirty: bool) -> str:
    dirty = ", with uncommitted changes" if is_dirty else ""
    return f"- Made by `make eval` at commit `{commit}`{dirty}"


def _changed(cards: Sequence[str]) -> str:
    return f"- **Cards edited after their first commit:** {', '.join(cards)}"


def _ending(accuracy: Accuracy) -> list[str]:
    parts = ["", "## Consultant", ""]
    parts += [
        "The older rounds were used to improve the assistant, so they prove nothing about it now.",
        "",
    ]
    parts += [line for each in accuracy.rounds for line in (*_round(each), "")]
    parts += ["", "## How it is counted", ""]
    parts += [f"- **{each.title}:** {each.meaning}" for each in ABOUT.values()]
    parts += ["- Free text cannot be compared by a program. Only whether it was found is counted."]
    return parts


def _details(results: Sequence[Result]) -> list[MetricResult]:
    return [_detail(ABOUT[each.metric], each) for each in results]


def _table(metrics: Sequence[MetricResult]) -> list[str]:
    lines = [
        f"| {each.title} | {each.measured or f'Not measured: {each.reason}'} | {each.target} |"
        for each in metrics
    ]
    return ["| Metric | Result | Target |", "|---|---|---|", *lines]


def _list(errors: Sequence[str]) -> list[str]:
    return [f"- {error}" for error in errors] or ["None."]


def _round(each: ConsultantRound) -> list[str]:
    result = each.measured
    if result is None:
        return [f"**Round {each.number}:** not measured, {each.reason}."]
    errors = [
        f"{wrong.id}, {wrong.question} Wanted: {wrong.wanted}. "
        f"Reply: {'no reply' if wrong.reply is None else ' '.join(wrong.reply.split())}"
        for wrong in result.errors
    ]
    return [
        f"**Round {each.number}:** {result.right} of {result.total}",
        "",
        f"- `{result.model}` ({', '.join(result.prompts)}), asked on {result.asked_on} at commit "
        f"`{result.commit}` for {result.cost_paise / 100:.2f} rupees",
        *[f"- {error}" for error in errors or ["No errors."]],
    ]
