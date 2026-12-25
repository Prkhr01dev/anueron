"""The only code that computes a figure, for the daily summary and for the consultant.

Metrics are the calls themselves and every numeric or choice question of a published playbook.
A name that is not in the catalogue is refused; everything else reaches SQL as a parameter.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Numeric,
    Select,
    String,
    and_,
    case,
    cast,
    func,
    literal,
    select,
)
from sqlalchemy.dialects.postgresql import JSONB, aggregate_order_by
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Call
from app.calls.selection import (
    EXCLUSIVE,
    CallOutcome,
    CallSelection,
    exclusive_outcome,
    selected,
    visible_to,
)
from app.core.errors import InvalidInput
from app.core.paging import AnyRow
from app.core.roles import Role
from app.evidence.models import FieldValue, ValueStatus
from app.playbooks.models import Playbook, PlaybookVersion
from app.playbooks.spec import ChoiceField, NumberField, PlaybookSpec

CALLS = "calls"
MIN_FOR_AVERAGE = 5


class Aggregate(StrEnum):
    COUNT = "count"
    AVERAGE = "average"


class Group(StrEnum):
    OUTCOME = "outcome"
    ANSWER = "answer"


@dataclass(frozen=True)
class Question:
    """One question as it was asked. Another range or list of choices makes another question."""

    playbook_id: UUID
    playbook: str
    field: NumberField | ChoiceField

    @property
    def definition(self) -> dict[str, object]:
        return self.field.model_dump(mode="json", exclude={"ask", "required"})


Catalogue = Mapping[str, Question]


@dataclass(frozen=True)
class MetricQuery:
    metric: str
    aggregate: Aggregate = Aggregate.COUNT
    group: Group | None = None
    filters: CallSelection = field(default_factory=CallSelection)


@dataclass(frozen=True)
class Source:
    """A counted record: a captured value, or for `calls` the call itself."""

    id: UUID
    call_id: UUID


@dataclass(frozen=True)
class GroupCount:
    name: str
    sources: Sequence[Source]


@dataclass(frozen=True)
class Measure:
    value: float | None
    """None when there are too few answers for an average."""
    sources: Sequence[Source]
    excluded: Sequence[Source]
    """Asked, but without a verified answer, so in no figure."""
    groups: Sequence[GroupCount] = ()

    @property
    def sample_size(self) -> int:
        return len(self.sources)

    @property
    def excluded_count(self) -> int:
        return len(self.excluded)


async def load_catalogue(session: AsyncSession) -> Catalogue:
    """Named after the newest version that asks the question, as in `product-feedback.price.v2`."""
    statement = (
        select(PlaybookVersion.version, PlaybookVersion.spec, Playbook.id, Playbook.name)
        .join(Playbook, Playbook.id == PlaybookVersion.playbook_id)
        .where(PlaybookVersion.published_at.is_not(None))
        .order_by(Playbook.name, Playbook.id, PlaybookVersion.version.desc())
    )
    catalogue: dict[str, Question] = {}
    seen: set[tuple[UUID, str]] = set()
    for version, saved_spec, playbook_id, name in await session.execute(statement):
        spec = PlaybookSpec.model_validate(saved_spec)
        for asked in spec.fields:
            if not isinstance(asked, NumberField | ChoiceField):
                continue
            question = Question(playbook_id, name, asked)
            identity = playbook_id, json.dumps(question.definition, sort_keys=True)
            if identity not in seen:
                seen.add(identity)
                catalogue[f"{spec.key}.{asked.key}.v{version}"] = question
    return catalogue


async def measure(
    session: AsyncSession, catalogue: Catalogue, query: MetricQuery, role: Role
) -> Measure:
    """`role` comes from the server, never from the model that asks (SECURITY M2)."""
    question = catalogue.get(query.metric)
    if question is None and query.metric != CALLS:
        raise InvalidInput("There is no such metric.")
    if (query.aggregate, query.group) not in _allowed(question):
        raise InvalidInput("This metric cannot be calculated or grouped that way.")
    rows = (await session.execute(_statement(question, query, role))).all()
    sources = {row.answer: _sources(row) for row in rows}
    counted = [row for row in rows if row.answer is not None]
    size = sum(len(sources[row.answer]) for row in counted)
    value: float | None = size
    if query.aggregate is Aggregate.AVERAGE:
        value = float(counted[0].average) if size >= MIN_FOR_AVERAGE else None
    every_source = [source for row in counted for source in sources[row.answer]]
    return Measure(
        value=value,
        sources=sorted(every_source, key=lambda source: source.id, reverse=True),
        excluded=sources.get(None, []),
        groups=[
            GroupCount(name, sources.get(name, [])) for name in _group_names(question, query.group)
        ],
    )


def _allowed(question: Question | None) -> set[tuple[Aggregate, Group | None]]:
    if question is None:
        return {(Aggregate.COUNT, None), (Aggregate.COUNT, Group.OUTCOME)}
    if isinstance(question.field, NumberField):
        return {(Aggregate.COUNT, None), (Aggregate.AVERAGE, None)}
    return {(Aggregate.COUNT, None), (Aggregate.COUNT, Group.ANSWER)}


def _group_names(question: Question | None, group: Group | None) -> Sequence[str]:
    """Every possible group in its own order, so that an empty one shows as zero."""
    if group is None:
        return []
    if question and isinstance(question.field, ChoiceField):
        return question.field.options
    return list(EXCLUSIVE)


def _sources(row: AnyRow) -> list[Source]:
    return [Source(*ids) for ids in zip(row.ids, row.call_ids, strict=True)]


def _statement(
    question: Question | None, query: MetricQuery, role: Role
) -> Select[*tuple[Any, ...]]:
    """One row per group; a row without an answer holds the excluded values."""
    population = _answers(question, query.group) if question else _calls(query.group)
    rows = population.where(*selected(query.filters), *visible_to(role)).subquery()
    newest_first = rows.c.id.desc()
    return select(
        rows.c.answer,
        func.round(func.avg(rows.c.number), 2).label("average"),
        func.array_agg(aggregate_order_by(rows.c.id, newest_first)).label("ids"),
        func.array_agg(aggregate_order_by(rows.c.call_id, newest_first)).label("call_ids"),
    ).group_by(rows.c.answer)


def _calls(group: Group | None) -> Select[*tuple[Any, ...]]:
    return select(
        Call.id,
        Call.id.label("call_id"),
        (exclusive_outcome if group else literal("")).label("answer"),
        cast(None, Numeric).label("number"),
    ).where(*selected(CallSelection(outcome=CallOutcome.ATTEMPTED)))


def _answers(question: Question, group: Group | None) -> Select[*tuple[Any, ...]]:
    number: ColumnElement[Any] = cast(None, Numeric)
    text = FieldValue.value[()].astext
    fits: ColumnElement[bool]
    if isinstance(question.field, NumberField):
        fits = func.jsonb_typeof(FieldValue.value) == "number"
        # Inside CASE, because PostgreSQL may otherwise convert a text before it checks the type.
        number = case((fits, cast(FieldValue.value, Numeric)))
    else:
        fits = text.in_(question.field.options)
    counted = and_(FieldValue.status == ValueStatus.VERIFIED, fits)
    return (
        select(
            FieldValue.id,
            FieldValue.call_id,
            case((counted, text if group else literal("", String))).label("answer"),
            number.label("number"),
        )
        .join(Call, Call.id == FieldValue.call_id)
        .join(PlaybookVersion, PlaybookVersion.id == Call.playbook_version_id)
        .where(
            PlaybookVersion.playbook_id == question.playbook_id,
            FieldValue.field_key == question.field.key,
            _asked(question),
        )
    )


def _asked(question: Question) -> ColumnElement[bool]:
    """Checked in the call's own copy, because a draft can change after a test call."""
    fields = func.jsonb_array_elements(Call.playbook_spec["fields"], type_=JSONB)
    asked = fields.column_valued("asked")
    definition = asked.op("-", return_type=JSONB)("ask").op("-", return_type=JSONB)("required")
    return select(asked).where(definition == cast(question.definition, JSONB)).exists()
