"""The 20 fixed questions for the consultant (FR-12, PRD 10), and what counts as right.

`make eval-consultant` asks them once and saves every reply. This only reads and counts.
"""

import json
import re
from collections.abc import Sequence
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Self

from pydantic import Field, TypeAdapter, ValidationError, model_validator

from app.assistant.choice import Period, Tool
from app.assistant.wording import NO_DATA, NOT_POSSIBLE, Tongue
from app.core.schemas import Schema

QUESTIONS, REPLIES = "consultant.json", "consultant-replies.json"
_DECLINES = frozenset(line[tongue] for line in (NO_DATA, NOT_POSSIBLE) for tongue in Tongue)


class Source(Schema):
    """Where the answer is, to prove without a model that the made-up shop holds it."""

    tool: Tool
    playbook: str
    name: str
    period: Period


class Question(Schema):
    id: Annotated[str, Field(pattern=r"^c\d\d$")]
    language: Tongue
    text: Annotated[str, Field(min_length=1)]
    read: tuple[Source, ...] = ()
    shows: tuple[str, ...] = ()
    """Every one of these must stand in the reply."""
    no_answer: str | None = None
    """Why no record holds it. The only right reply is then to say so."""

    @model_validator(mode="after")
    def _one_kind(self) -> Self:
        if bool(self.shows and self.read) == (self.no_answer is not None):
            raise ValueError("give either read and shows, or no_answer")
        return self


class Replies(Schema):
    questions_sha256: str
    commit: str
    asked_on: str
    model: str
    prompts: list[str]
    cost_paise: int
    replies: dict[str, str]


class Measured(Schema):
    right: int
    total: int
    errors: list[str]
    about: str


def is_right(question: Question, reply: str) -> bool:
    if question.no_answer is not None:
        return reply.strip() in _DECLINES
    # The last line names the records and their dates, so a figure there answers nothing.
    answer = reply.rpartition("\n\n")[0]
    return all(_stands_in(answer, wanted) for wanted in question.shows)


def _stands_in(text: str, wanted: str) -> bool:
    """As a whole: 4 is not in 14, 4.2 or 1,400."""
    return bool(re.search(rf"(?<![\w.,]){re.escape(wanted)}(?![\w]|[.,]\d)", text))


def read_questions(folder: Path) -> list[Question]:
    return TypeAdapter(list[Question]).validate_json((folder / QUESTIONS).read_bytes())


def fingerprint(folder: Path) -> str:
    return sha256((folder / QUESTIONS).read_bytes()).hexdigest()


def measured(folder: Path) -> Measured | str:
    """The result, or why there is none."""
    try:
        saved = Replies.model_validate_json((folder / REPLIES).read_bytes())
        questions = read_questions(folder)
    except FileNotFoundError:
        return "run `make eval-consultant`"
    except (json.JSONDecodeError, ValidationError):
        return f"{REPLIES} cannot be read"
    if saved.questions_sha256 != fingerprint(folder):
        return "the questions changed after they were asked"
    wrong = [each for each in questions if not is_right(each, saved.replies.get(each.id, ""))]
    return Measured(
        right=len(questions) - len(wrong),
        total=len(questions),
        errors=[_error(each, saved.replies.get(each.id)) for each in wrong],
        about=f"`{saved.model}` ({', '.join(saved.prompts)}), asked on {saved.asked_on} at commit "
        f"`{saved.commit}` for {saved.cost_paise / 100:.2f} rupees",
    )


def _error(question: Question, reply: str | None) -> str:
    wanted = " and ".join(question.shows) or f"to say that it is not known ({question.no_answer})"
    said = "no reply" if reply is None else " ".join(reply.split())
    return f"{question.id}, {question.text} Wanted: {wanted}. Reply: {said}"


def lines(result: Measured | str) -> Sequence[str]:
    """The section of the report."""
    if isinstance(result, str):
        return [f"Not measured: {result}."]
    return [f"- {result.about}", *[f"- {error}" for error in result.errors or ["No errors."]]]
