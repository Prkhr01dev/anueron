"""What we ask the model for, and how its answer becomes values. Nothing here can verify one."""

from collections import Counter
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from enum import StrEnum
from itertools import groupby
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, Field, FiniteFloat, StringConstraints, create_model
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Utterance
from app.core.db import JsonObject
from app.core.logging import log_event
from app.core.schemas import Schema
from app.core.text import tidy
from app.core.units import DOZEN, is_dozen, names_no_thing, unit_in
from app.evidence.checks import was_taken_off
from app.evidence.models import ReviewReason, ValueStatus
from app.evidence.numbers import numbers_in
from app.evidence.phones import mask_lines
from app.evidence.schemas import LineItem
from app.playbooks.spec import (
    AddressField,
    ChoiceField,
    DateField,
    LineItemsField,
    NumberField,
    PlaybookField,
    PlaybookSpec,
    TextField,
)

MAX_LINES = 50
# PostgreSQL cannot store a NUL character.
_Text = Annotated[
    str,
    StringConstraints(max_length=2000, strip_whitespace=True),
    AfterValidator(lambda text: text.replace("\0", "")),
]
# A person reads it in a warning, so nothing hidden may change how that looks.
_Name = Annotated[_Text, StringConstraints(max_length=200), AfterValidator(tidy)]


class _Outcome(StrEnum):
    STATED = "stated"
    NOT_STATED = "not_stated"
    REFUSED = "refused"


class Cited(Schema):
    """A line of the transcript that the model points at."""

    id: Annotated[str, StringConstraints(pattern=r"^u\d{1,6}$")]
    quote: _Text


_Evidence = Annotated[list[Cited], Field(max_length=20)]


class _Line(Schema):
    evidence: _Evidence
    name: _Name | None
    product: _Name | None
    quantity: FiniteFloat | None
    unit: _Name | None


# The order counts. A model writes from the top, so it must find the words before it judges them:
# with `status` first it called clear orders refused (measured on 26 Dec 2026).
class _Single(Schema):
    evidence: _Evidence
    value: object | None
    status: _Outcome


class _Lines(Schema):
    items: Annotated[list[_Line], Field(max_length=MAX_LINES)]
    # Used only without items. Before them, the model did not copy the same words twice.
    evidence: _Evidence
    status: _Outcome


_Answer = _Single | _Lines


@dataclass(frozen=True)
class ItemMatch:
    """What the business's own list says about a spoken item."""

    item_id: UUID | None = None
    item: str | None = None
    factor: int | None = 1
    problem: ReviewReason | None = None


@dataclass(frozen=True)
class Heard:
    """An item as it was said, and the entry of the list that the model takes it for."""

    name: str
    unit: str | None
    chosen: str | None


@dataclass(frozen=True)
class ItemList:
    """The business's own list. Supplied at startup: this package knows nothing about products."""

    names: Callable[[AsyncSession], Awaitable[Sequence[str]]]
    match: Callable[[AsyncSession, Heard], Awaitable[ItemMatch]]


@dataclass(frozen=True)
class Draft:
    """One value before anything has checked it."""

    field_key: str
    status: ValueStatus
    item_index: int = 0
    value: object | None = None
    problem: ReviewReason | None = None
    quotes: Mapping[UUID, str] = field(default_factory=dict)
    chosen: str | None = None
    """Only a hint of the model. The list decides whether it holds."""


def answer_shape(spec: PlaybookSpec) -> type[BaseModel]:
    """One entry per playbook field. Aliased, because a key may be a name Pydantic uses itself."""
    entries: dict[str, Any] = {
        f"field_{index}": (_answer_type(asked), Field(alias=asked.key))
        for index, asked in enumerate(spec.fields)
    }
    return create_model("Answers", __base__=Schema, **entries)


def _answer_type(asked: PlaybookField) -> type[_Single] | type[_Lines]:
    value: Any
    match asked:
        case LineItemsField():
            return _Lines
        case TextField() | AddressField():
            value = _Text
        case NumberField():
            value = FiniteFloat
        case ChoiceField():
            value = Literal[tuple(asked.options)]
        case DateField():
            value = date
    return create_model(f"{asked.type.title()}Answer", __base__=_Single, value=(value | None, ...))


def call_data(lines: Sequence[Utterance], called_on: date) -> JsonObject:
    """What a model may see of a call: no name, and no phone number that was read out."""
    texts: list[str] = []
    for _, spoken in groupby(lines, key=lambda line: line.speaker):
        texts += mask_lines([line.text for line in spoken])
    return {
        "called_on": called_on.strftime("%Y-%m-%d, %A"),
        "transcript": [
            {"id": _label(line), "speaker": line.speaker, "text": text}
            for line, text in zip(lines, texts, strict=True)
        ],
    }


def questions(spec: PlaybookSpec) -> list[JsonObject]:
    return [asked.model_dump(mode="json", exclude={"required"}) for asked in spec.fields]


def nothing_stated(spec: PlaybookSpec) -> list[Draft]:
    return [Draft(asked.key, ValueStatus.NOT_STATED) for asked in spec.fields]


def read_answers(spec: PlaybookSpec, answers: BaseModel, lines: Sequence[Utterance]) -> list[Draft]:
    ids = line_ids(lines)
    return [
        draft
        for index, asked in enumerate(spec.fields)
        for draft in _drafts(asked, getattr(answers, f"field_{index}"), ids)
    ]


def without_taken_off(drafts: Sequence[Draft], lines: Sequence[Utterance]) -> list[Draft]:
    """The model leaves such a line in when the transcript misheard the contact's own words."""
    names = [draft.value.name for draft in drafts if isinstance(draft.value, LineItem)]
    kept: list[Draft] = []
    places: Counter[str] = Counter()
    for draft in drafts:
        if isinstance(draft.value, LineItem):
            if was_taken_off(draft.value.name, names, lines, draft.quotes):
                log_event("line.taken_off")
                continue
            draft = replace(draft, item_index=places[draft.field_key])
            places[draft.field_key] += 1
        kept.append(draft)
    left = {draft.field_key for draft in kept}
    gone = dict.fromkeys(draft.field_key for draft in drafts if draft.field_key not in left)
    return kept + [Draft(key, ValueStatus.NOT_STATED) for key in gone]


async def match_items(
    session: AsyncSession, drafts: Sequence[Draft], items: ItemList
) -> list[Draft]:
    return [
        await _matched(session, draft, draft.value, items)
        if isinstance(draft.value, LineItem)
        else draft
        for draft in drafts
    ]


def line_ids(lines: Sequence[Utterance]) -> dict[str, UUID]:
    """Each line under the short name that `call_data` gave it."""
    return {_label(line): line.id for line in lines}


def _label(line: Utterance) -> str:
    return f"u{line.seq}"


def _drafts(asked: PlaybookField, answer: _Answer, ids: Mapping[str, UUID]) -> list[Draft]:
    if answer.status is _Outcome.NOT_STATED:
        return [Draft(asked.key, ValueStatus.NOT_STATED)]
    if answer.status is _Outcome.REFUSED:
        quotes, _ = quotes_in(answer.evidence, ids)
        return [Draft(asked.key, ValueStatus.REFUSED, quotes=quotes)]
    if isinstance(answer, _Lines):
        said = [_with_real_amount(_with_real_name(line)) for line in answer.items] or [
            _Line(evidence=answer.evidence, name=None, product=None, quantity=None, unit=None)
        ]
        return [
            replace(
                _draft(
                    asked.key,
                    LineItem(name=line.name, quantity=_whole(line.quantity), unit=line.unit),
                    line.evidence,
                    ids,
                    index=index,
                    clear=bool(line.name and line.quantity is not None),
                ),
                chosen=line.product,
            )
            for index, line in enumerate(said)
        ]
    value = answer.value if isinstance(answer, _Single) else None
    if isinstance(value, float):
        value = _whole(value)
    elif isinstance(value, date):
        value = value.isoformat()
    clear = value not in (None, "")
    return [_draft(asked.key, value if clear else None, answer.evidence, ids, clear=clear)]


def _with_real_name(line: _Line) -> _Line:
    """ "10 pieces" says how many, not of what. The name stays open, so a person must choose it."""
    if line.name and names_no_thing(line.name):
        return line.model_copy(update={"name": None, "unit": line.unit or unit_in(line.name)})
    return line


def _with_real_amount(line: _Line) -> _Line:
    """The model sometimes writes "two dozen" as 24 dozen. The words it quotes settle it."""
    if line.quantity is None or not is_dozen(line.unit):
        return line
    heard = numbers_in("\n".join(cited.quote for cited in line.evidence))
    if line.quantity in heard and line.quantity * DOZEN not in heard:
        return line.model_copy(update={"quantity": line.quantity / DOZEN})
    return line


def _draft(
    key: str,
    value: object | None,
    evidence: Sequence[Cited],
    ids: Mapping[str, UUID],
    *,
    clear: bool,
    index: int = 0,
) -> Draft:
    quotes, all_real = quotes_in(evidence, ids)
    problem = None
    if not clear:
        problem = ReviewReason.UNCLEAR
    elif not quotes or not all_real:
        problem = ReviewReason.NO_EVIDENCE
    return Draft(key, ValueStatus.NEEDS_REVIEW, index, value, problem, quotes)


def quotes_in(evidence: Sequence[Cited], ids: Mapping[str, UUID]) -> tuple[dict[UUID, str], bool]:
    """Two quotes from one line are kept as two lines of text."""
    quotes: dict[UUID, str] = {}
    for cited in evidence:
        if line := ids.get(cited.id):
            quotes[line] = f"{quotes[line]}\n{cited.quote}" if line in quotes else cited.quote
    return quotes, all(cited.id in ids for cited in evidence)


def _whole(number: float | None) -> float | None:
    return int(number) if number is not None and number.is_integer() else number


async def _matched(session: AsyncSession, draft: Draft, line: LineItem, items: ItemList) -> Draft:
    if not line.name:
        return draft
    match = await items.match(session, Heard(line.name, line.unit, draft.chosen))
    found = {"item_id": match.item_id, "item": match.item, "factor": match.factor}
    problem = draft.problem or match.problem
    # Nobody is asked how many they want of a thing that is not sold.
    if match.problem is ReviewReason.NO_MATCH and problem is ReviewReason.UNCLEAR:
        problem = ReviewReason.NO_MATCH
    return replace(draft, value=line.model_copy(update=found), problem=problem)
