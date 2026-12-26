from collections.abc import Collection, Sequence
from datetime import date
from uuid import UUID

from sqlalchemy import ColumnElement, Select, exists, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.calls.models import Call
from app.calls.selection import on_day, visible_to
from app.core.fields import FieldType
from app.core.paging import AnyRow
from app.core.roles import Role
from app.evidence.models import FieldValue, ValueStatus
from app.playbooks.models import Playbook, PlaybookVersion
from app.themes.models import AnswerGrouping, GroupedAnswer, Theme


async def lock_playbook_of(session: AsyncSession, call_id: UUID) -> UUID:
    """One call at a time, so the last of two finished together sees the other's answers."""
    statement = (
        select(Playbook.id)
        .join(PlaybookVersion, PlaybookVersion.playbook_id == Playbook.id)
        .join(Call, Call.playbook_version_id == PlaybookVersion.id)
        .where(Call.id == call_id)
        .with_for_update(key_share=True, of=Playbook)
    )
    return (await session.scalars(statement)).one()


def open_answers(playbook_id: UUID, field_key: str, day: date) -> Select[UUID]:
    """Verified answers of that day in India, from calls that asked for free text."""
    asked = [{"key": field_key, "type": FieldType.TEXT}]
    return (
        select(FieldValue.id)
        .join(Call, Call.id == FieldValue.call_id)
        .join(PlaybookVersion, PlaybookVersion.id == Call.playbook_version_id)
        .where(
            PlaybookVersion.playbook_id == playbook_id,
            FieldValue.field_key == field_key,
            FieldValue.status == ValueStatus.VERIFIED,
            func.jsonb_typeof(FieldValue.value) == "string",
            Call.playbook_spec["fields"].contains(asked),
            on_day(Call.started_at, day),
        )
    )


async def newest_answers(
    session: AsyncSession, playbook_id: UUID, field_key: str, day: date, limit: int
) -> Sequence[UUID]:
    statement = open_answers(playbook_id, field_key, day).order_by(FieldValue.id.desc())
    return (await session.scalars(statement.limit(limit))).all()


async def add_grouping(
    session: AsyncSession, answers: Collection[UUID], **values: object
) -> UUID | None:
    """None when these very answers were asked for before."""
    # The clock, not the transaction's start: one that waited for the lock is the later one.
    at = func.clock_timestamp()
    grouping = insert(AnswerGrouping).values(created_at=at, **values).on_conflict_do_nothing()
    grouping_id = await session.scalar(grouping.returning(AnswerGrouping.id))
    if grouping_id:
        rows = [{"grouping_id": grouping_id, "field_value_id": answer} for answer in answers]
        await session.execute(insert(GroupedAnswer), rows)
    return grouping_id


async def waiting(session: AsyncSession, grouping_id: UUID) -> AnswerGrouping | None:
    """None once it is done, deleted, or replaced by one with later answers."""
    newer = _newer_than(AnswerGrouping)
    statement = select(AnswerGrouping).where(
        AnswerGrouping.id == grouping_id, AnswerGrouping.grouped_at.is_(None), ~newer
    )
    return await session.scalar(statement)


async def answers_of(session: AsyncSession, grouping_id: UUID) -> Sequence[AnyRow]:
    statement = (
        select(FieldValue.id, FieldValue.value)
        .join(GroupedAnswer, GroupedAnswer.field_value_id == FieldValue.id)
        .where(GroupedAnswer.grouping_id == grouping_id)
        .order_by(FieldValue.id)
    )
    return (await session.execute(statement)).all()


async def lock_grouping(session: AsyncSession, grouping_id: UUID) -> AnswerGrouping | None:
    return await session.get(AnswerGrouping, grouping_id, with_for_update=True)


async def assign(
    session: AsyncSession, grouping_id: UUID, theme_id: UUID, answers: Collection[UUID]
) -> None:
    await session.execute(
        update(GroupedAnswer)
        .where(GroupedAnswer.grouping_id == grouping_id, GroupedAnswer.field_value_id.in_(answers))
        .values(theme_id=theme_id)
    )


async def grouped(
    session: AsyncSession, day: date, playbook_id: UUID | None, role: Role
) -> Sequence[AnyRow]:
    """The latest finished grouping of each question.

    A label may repeat what one person said, so a role sees a grouping only if it may see every
    call in it.
    """
    hidden = (
        exists()
        .where(
            GroupedAnswer.grouping_id == AnswerGrouping.id,
            GroupedAnswer.field_value_id == FieldValue.id,
            FieldValue.call_id.not_in(select(Call.id).where(*visible_to(role))),
        )
        .correlate(AnswerGrouping)
    )
    statement = (
        select(
            AnswerGrouping.id,
            AnswerGrouping.playbook_id,
            AnswerGrouping.field_key,
            AnswerGrouping.question,
            Playbook.name.label("playbook"),
        )
        .join(Playbook, Playbook.id == AnswerGrouping.playbook_id)
        .where(
            AnswerGrouping.day == day,
            AnswerGrouping.grouped_at.is_not(None),
            ~_newer_than(AnswerGrouping, finished=True),
            ~hidden,
        )
        .order_by(Playbook.name, AnswerGrouping.playbook_id, AnswerGrouping.field_key)
    )
    if playbook_id:
        statement = statement.where(AnswerGrouping.playbook_id == playbook_id)
    return (await session.execute(statement)).all()


async def theme_of_answers(session: AsyncSession, grouping_id: UUID) -> Sequence[AnyRow]:
    """One row for each answer, with its theme's label or none."""
    statement = (
        select(GroupedAnswer.field_value_id, FieldValue.call_id, Theme.label, Theme.id)
        .join(FieldValue, FieldValue.id == GroupedAnswer.field_value_id)
        .outerjoin(Theme, Theme.id == GroupedAnswer.theme_id)
        .where(GroupedAnswer.grouping_id == grouping_id)
        .order_by(GroupedAnswer.field_value_id.desc())
    )
    return (await session.execute(statement)).all()


def _newer_than(grouping: type[AnswerGrouping], *, finished: bool = False) -> ColumnElement[bool]:
    other = aliased(AnswerGrouping)
    conditions = [
        other.day == grouping.day,
        other.playbook_id == grouping.playbook_id,
        other.field_key == grouping.field_key,
        other.created_at > grouping.created_at,
    ]
    if finished:
        conditions.append(other.grouped_at.is_not(None))
    return select(other.id).where(*conditions).correlate(grouping).exists()
