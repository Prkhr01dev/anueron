from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, cast
from uuid import UUID

from sqlalchemy import ColumnElement, Select, and_, exists, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Call, Utterance
from app.calls.selection import visible_to
from app.core.db import JsonObject
from app.core.fields import FieldType
from app.core.roles import Role
from app.evidence.models import FieldValue, ReviewReason, ValueEvidence, ValueStatus
from app.evidence.schemas import CheckedValue, Quote


async def captured_values(session: AsyncSession, call_id: UUID) -> list[CheckedValue]:
    """Every value from one call, with the words behind it."""
    return await _with_quotes(session, FieldValue.call_id == call_id)


async def captured_value(session: AsyncSession, value_id: UUID, role: Role) -> CheckedValue | None:
    chosen = and_(FieldValue.id == value_id, FieldValue.call_id.in_(_visible_calls(role)))
    return next(iter(await _with_quotes(session, chosen)), None)


@dataclass(frozen=True)
class Passage:
    """Where in a call's recording one quote is."""

    call_id: UUID
    text: str
    quote: str
    start_ms: int
    end_ms: int


async def passages(session: AsyncSession, value_id: UUID, role: Role) -> list[Passage]:
    statement = (
        select(
            Utterance.call_id,
            Utterance.text,
            ValueEvidence.quote,
            Utterance.start_ms,
            Utterance.end_ms,
        )
        .join(ValueEvidence, ValueEvidence.utterance_id == Utterance.id)
        .where(
            ValueEvidence.field_value_id == value_id,
            Utterance.call_id.in_(_visible_calls(role)),
        )
        .order_by(Utterance.seq)
    )
    return [Passage(*row) for row in await session.execute(statement)]


async def values_of(session: AsyncSession, call_id: UUID) -> Sequence[FieldValue]:
    statement = (
        select(FieldValue)
        .where(FieldValue.call_id == call_id)
        .order_by(FieldValue.field_key, FieldValue.item_index)
        .execution_options(populate_existing=True)
    )
    return (await session.scalars(statement)).all()


async def has_values(session: AsyncSession, call_id: UUID) -> bool:
    found = select(exists().where(FieldValue.call_id == call_id))
    return bool(await session.scalar(found))


async def quotes_of(session: AsyncSession, call_id: UUID) -> Mapping[UUID, dict[UUID, str]]:
    """By value, then by utterance."""
    quotes: defaultdict[UUID, dict[UUID, str]] = defaultdict(dict)
    statement = select(ValueEvidence).where(ValueEvidence.call_id == call_id)
    for evidence in await session.scalars(statement):
        quotes[evidence.field_value_id][evidence.utterance_id] = evidence.quote
    return quotes


async def settle(session: AsyncSession, value_id: UUID, **result: object) -> None:
    """Only a value still waiting for its check, so a slow worker cannot undo a finished one."""
    await session.execute(
        update(FieldValue)
        .where(
            FieldValue.id == value_id,
            FieldValue.status == ValueStatus.NEEDS_REVIEW,
            FieldValue.review_reason == ReviewReason.NOT_CHECKED,
        )
        .values(**result)
    )


def _visible_calls(role: Role) -> Select[UUID]:
    return select(Call.id).where(*visible_to(role))


async def _with_quotes(session: AsyncSession, chosen: ColumnElement[bool]) -> list[CheckedValue]:
    evidence = (
        select(ValueEvidence.field_value_id, Utterance)
        .join(Utterance, Utterance.id == ValueEvidence.utterance_id)
        .join(FieldValue, FieldValue.id == ValueEvidence.field_value_id)
        .where(chosen)
        .order_by(Utterance.seq)
    )
    quotes = defaultdict(list)
    for value_id, said in await session.execute(evidence):
        quotes[value_id].append(Quote.of(said))
    values = (
        select(FieldValue, Call.playbook_spec)
        .join(Call, Call.id == FieldValue.call_id)
        .where(chosen)
        .order_by(FieldValue.field_key, FieldValue.item_index)
    )
    return [
        CheckedValue(
            id=value.id,
            type=_type_of(spec, value.field_key),
            field_key=value.field_key,
            item_index=value.item_index,
            status=value.status,
            review_reason=value.review_reason,
            value=value.value,
            quotes=quotes[value.id],
        )
        for value, spec in await session.execute(values)
    ]


def _type_of(spec: JsonObject, key: str) -> FieldType | None:
    """From the saved spec as it is: rules that came later must not hide an old answer."""
    fields = cast(list[dict[str, Any]], spec.get("fields") or [])
    type_ = next((each.get("type") for each in fields if each.get("key") == key), None)
    return FieldType(str(type_)) if type_ in FieldType else None
