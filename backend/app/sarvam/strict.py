"""Asking a model for JSON that code can trust: a plain schema, our own check, one repair."""

from collections.abc import Callable, Sequence

from app.core.db import JsonObject
from app.core.external import TryAgainLater
from app.core.prompts import Prompt
from app.core.schemas import Schema
from app.sarvam.chat import LanguageModels
from app.sarvam.usage import Purpose

# The shapes used here hold many short fields and no long quotes.
_AGAINST_RUNNING_ON = 0.3


class StrictShape(Schema):
    """Give no field a default, and never `None`: "nothing" is an empty text or list."""


class Rejected(Exception):
    """An answer that fits its schema but breaks a rule. The reasons never quote anyone."""

    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = tuple(problems)


async def write_checked[Shape: StrictShape, Result](
    models: LanguageModels,
    shape: type[Shape],
    prompt: Prompt,
    data: JsonObject,
    check: Callable[[Shape], Result],
) -> Result:
    """`check` raises `Rejected`. The model gets the reasons once; a second refusal is raised."""
    try:
        return await _attempt(models, shape, prompt, data, check)
    except Rejected as rejected:
        repair = {**data, "your_last_answer_was_rejected_because": list(rejected.problems)}
    return await _attempt(models, shape, prompt, repair, check)


async def _attempt[Shape: StrictShape, Result](
    models: LanguageModels,
    shape: type[Shape],
    prompt: Prompt,
    data: JsonObject,
    check: Callable[[Shape], Result],
) -> Result:
    try:
        answer = await models.write_json(
            shape, prompt.text, data, Purpose(prompt.version), penalty=_AGAINST_RUNNING_ON
        )
    except TryAgainLater as failure:
        if failure.code != "model_bad_answer":
            raise
        raise Rejected(["It did not fit the schema."]) from None
    return check(answer)
