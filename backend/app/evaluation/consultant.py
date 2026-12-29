"""The fixed questions for the consultant (FR-12, PRD 10), 20 a round, and what counts as right.

`make eval-consultant` asks the newest round once and saves every reply. This only reads and counts.
After a change to the assistant, a new round is written first: the old one was looked at.
"""

import json
import re
from datetime import date
from hashlib import sha256
from pathlib import Path
from typing import Annotated, Self

from pydantic import Field, TypeAdapter, ValidationError, model_validator

from app.assistant.choice import Period, Tool
from app.assistant.wording import NO_DATA, NOT_POSSIBLE, Tongue
from app.core.schemas import Schema
from app.evaluation.schemas import ConsultantRound, Measured, WrongReply

ROUNDS = ("consultant", "consultant-2", "consultant-3")
# In the first round nobody counted the language. Since the second, a reply in another is wrong.
_ANY_LANGUAGE = ROUNDS[0]
_HINDI = re.compile(r"[\u0900-\u097f]")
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
    asked_on: date
    model: str
    prompts: list[str]
    cost_paise: int
    replies: dict[str, str]


def questions_file(folder: Path, name: str) -> Path:
    return folder / f"{name}.json"


def replies_file(folder: Path, name: str) -> Path:
    return folder / f"{name}-replies.json"


def is_right(question: Question, reply: str, *, any_language: bool = False) -> bool:
    if question.no_answer is not None:
        return reply.strip() in _DECLINES
    # The last line names the records and their dates, so a figure there answers nothing.
    answer = reply.rpartition("\n\n")[0]
    if not (any_language or _in_its_letters(question, answer)):
        return False
    return all(_stands_in(answer, wanted) for wanted in question.shows)


def _in_its_letters(question: Question, answer: str) -> bool:
    """Only up to the first colon, because saved names and questions keep their own letters."""
    is_hindi = bool(_HINDI.search(re.split(r":|\n", answer)[0]))
    return is_hindi == (question.language is Tongue.HINDI)


def _stands_in(text: str, wanted: str) -> bool:
    """As a whole: 4 is not in 14, 4.2 or 1,400."""
    return bool(re.search(rf"(?<![\w.,]){re.escape(wanted)}(?![\w]|[.,]\d)", text))


def read_questions(folder: Path, name: str) -> list[Question]:
    return TypeAdapter(list[Question]).validate_json(questions_file(folder, name).read_bytes())


def fingerprint(folder: Path, name: str) -> str:
    return sha256(questions_file(folder, name).read_bytes()).hexdigest()


def measured(folder: Path, name: str) -> Measured | str:
    """The result of one round, or why there is none."""
    try:
        saved = Replies.model_validate_json(replies_file(folder, name).read_bytes())
        questions = read_questions(folder, name)
    except FileNotFoundError:
        return "its questions were not asked"
    except (json.JSONDecodeError, ValidationError):
        return "its saved replies cannot be read"
    if saved.questions_sha256 != fingerprint(folder, name):
        return "the questions changed after they were asked"
    wrong = [
        each
        for each in questions
        if not is_right(each, saved.replies.get(each.id, ""), any_language=name == _ANY_LANGUAGE)
    ]
    return Measured(
        right=len(questions) - len(wrong),
        total=len(questions),
        errors=tuple(_wrong_reply(each, saved.replies.get(each.id)) for each in wrong),
        model=saved.model,
        prompts=tuple(saved.prompts),
        asked_on=saved.asked_on,
        commit=saved.commit,
        cost_paise=saved.cost_paise,
    )


def _wrong_reply(question: Question, reply: str | None) -> WrongReply:
    return WrongReply(
        id=question.id,
        question=question.text,
        wanted=" and ".join(question.shows)
        or f"to say that it is not known ({question.no_answer})",
        reply=reply,
    )


def all_rounds(folder: Path) -> tuple[ConsultantRound, ...]:
    """Newest first."""
    found = [(number, measured(folder, name)) for number, name in enumerate(ROUNDS, start=1)]
    return tuple(
        ConsultantRound(number=number, measured=None, reason=result)
        if isinstance(result, str)
        else ConsultantRound(number=number, measured=result, reason=None)
        for number, result in reversed(found)
    )
