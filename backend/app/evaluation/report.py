"""Writes the report as Markdown. It has no name, no quoted words and no phone number."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from statistics import median

from app.evaluation import consultant
from app.evaluation.inputs import Inputs
from app.evaluation.score import Score
from app.results.service import RESPONDENTS

# PRD section 10.
PLANNED_HELD_OUT = 20


@dataclass(frozen=True)
class Results:
    inputs: Inputs
    scores: Mapping[str, Score]
    """By persona."""
    playbooks: Mapping[str, str]
    """The playbook of each persona."""
    unapproved_changes: int
    versions: Sequence[tuple[str, str]]
    consultant: Mapping[str, consultant.Measured | str]
    """By round, oldest first: the result, or why there is none."""


def write(results: Results) -> str:
    inputs = results.inputs
    held_out, tuning = inputs.splits.held_out, inputs.splits.tuning
    made = sum(persona in inputs.calls for persona in held_out)
    dirty = ", with uncommitted changes" if inputs.uncommitted else ""
    parts = [
        "# Evaluation",
        f"**{RESPONDENTS}.** People we know played shopkeepers and customers from persona cards. "
        "These figures show how well Anueron works, and nothing about real demand.",
        f"- Made by `make eval` at commit `{inputs.commit}`{dirty}",
        f"- Held-out calls: {made} made, {len(held_out)} listed, {PLANNED_HELD_OUT} planned",
        "- Models and prompts: "
        + (", ".join(f"`{model}` ({prompt})" for model, prompt in results.versions) or "none"),
    ]
    if inputs.changed_cards:
        parts.append(
            f"- **Cards edited after their first commit:** {', '.join(inputs.changed_cards)}"
        )
    parts += ["", "## Held-out calls", "", *_table(results, held_out)]
    for playbook in sorted({results.playbooks[persona] for persona in held_out}):
        chosen = [persona for persona in held_out if results.playbooks[persona] == playbook]
        parts += ["", f"### {playbook}", "", *_table(results, chosen, overall=False)]
    parts += ["", "## Every error in the held-out calls", "", *_errors(results, held_out)]
    if tuning:
        parts += [
            "",
            "## Tuning calls",
            "",
            "Used while building, so these figures prove nothing.",
            "",
            *_table(results, tuning, overall=False),
            "",
            *_errors(results, tuning),
        ]
    parts += ["", "## Consultant", "", *_rounds(results)]
    parts += ["", "## How it is counted", "", *_DEFINITIONS]
    return "\n".join(parts) + "\n"


_DEFINITIONS = (
    "- **Order line accuracy:** verified lines whose product, quantity and unit match the card.",
    "- **Coverage:** verified values among those the card says to give. Each product is one value. "
    "A wrong value counts here and is listed as an error.",
    "- **False values:** anything filled in where the card gives nothing, even if it still waits "
    "for a person.",
    "- **Evidence accuracy:** needs `by_ear.json` with every verified value; a part is not enough.",
    "- **Processing time:** from the saved recording to the first proposal. "
    "Calls without a proposal have none.",
    "- **Consultant accuracy:** the newest round of 20 fixed questions about a made-up shop, each "
    "asked once. The older rounds were used to improve the assistant. Right means "
    "that every expected figure or name stands in the reply. Five have no answer in the records, "
    "and only saying so is right. A wrong sentence beside a right figure is not noticed.",
    "- Free text cannot be compared by a program. Only whether it was found is counted.",
)


def _table(results: Results, personas: Sequence[str], *, overall: bool = True) -> list[str]:
    total = sum((results.scores[persona] for persona in personas), Score())
    rows = [
        ("Order line accuracy", _share(total.right_lines, total.lines), "≥ 95%"),
        ("Coverage", _share(total.found, total.given), "≥ 80%"),
        ("False values", str(total.invented), "0"),
        ("Evidence accuracy", _evidence(results, total), "≥ 95%"),
        ("Processing time, median", _time(total.seconds), "≤ 2 min"),
    ]
    if overall:
        rows += [
            ("Unapproved changes, whole business", str(results.unapproved_changes), "0"),
            (
                "Consultant accuracy",
                _consultant(results.consultant[consultant.ROUNDS[-1]]),
                "≥ 18 of 20",
            ),
        ]
    lines = [f"| {metric} | {result} | {target} |" for metric, result, target in rows]
    return ["| Metric | Result | Target |", "|---|---|---|", *lines]


def _consultant(result: consultant.Measured | str) -> str:
    if isinstance(result, str):
        return f"Not measured: {result}"
    return f"{result.right} of {result.total}"


def _rounds(results: Results) -> list[str]:
    return [
        line
        for name, result in results.consultant.items()
        for line in (*consultant.lines(name, result), "")
    ]


def _share(part: int, whole: int) -> str:
    # Rounded down, so 94.96% never looks like the target of 95%.
    return f"{part * 1000 // whole / 10}% ({part} of {whole})" if whole else "Not measured: none"


def _evidence(results: Results, total: Score) -> str:
    by_ear = results.inputs.by_ear
    played = [value for value in total.verified if value in by_ear]
    if len(played) < len(total.verified):
        return f"Not measured: {len(played)} of {len(total.verified)} clips were played"
    return _share(sum(by_ear[value] for value in played), len(played))


def _time(seconds: Sequence[float]) -> str:
    if not seconds:
        return "Not measured: no proposals"
    return f"{median(seconds):.0f} s ({len(seconds)} calls)"


def _errors(results: Results, personas: Sequence[str]) -> list[str]:
    found = [error for persona in personas for error in results.scores[persona].errors]
    found += [
        f"{persona}: the value `{value}` is not heard in its clip"
        for persona in personas
        for value in results.scores[persona].verified
        if results.inputs.by_ear.get(value) is False
    ]
    return [f"- {error}" for error in found] or ["None."]
