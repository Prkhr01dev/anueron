from uuid import UUID

from sqlalchemy import ColumnElement, Select, exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.calls.models import Call
from app.calls.selection import (
    EXCLUSIVE,
    CallOutcome,
    exclusive_outcome,
    may_name_an_address,
    visible_to,
)
from app.contacts.models import Consent, ConsentPurpose
from app.core.paging import AnyRow, PageRequest, Slice, paginate
from app.core.roles import Role
from app.evidence.models import FieldValue

_FINISHED = [
    state
    for outcome in (CallOutcome.COMPLETED, CallOutcome.ENDED_EARLY)
    for state in EXCLUSIVE[outcome]
]


def _public() -> list[ColumnElement[bool]]:
    """Finished calls marked public, whose contact agreed to a public demo and still does.

    Stricter than the demo login, which also shows our own testers' browser calls: they have no
    contact, so nobody's agreement is on record.
    """
    return [
        *visible_to(Role.DEMO),
        Call.contact_id.is_not(None),
        Call.state.in_(_FINISHED),
    ]


def _calls() -> Select[*tuple[object, ...]]:
    return select(
        Call.id,
        Call.playbook_spec,
        Call.started_at,
        Call.recording_ms,
        exclusive_outcome.label("outcome"),
    ).where(*_public())


async def calls(session: AsyncSession, page: PageRequest) -> Slice[AnyRow]:
    return await paginate(session, _calls(), Call.id, page)


async def call(session: AsyncSession, call_id: UUID) -> AnyRow | None:
    return (await session.execute(_calls().where(Call.id == call_id))).one_or_none()


async def call_of_value(session: AsyncSession, value_id: UUID) -> AnyRow | None:
    chosen = select(FieldValue.call_id).where(FieldValue.id == value_id)
    return (await session.execute(_calls().where(Call.id.in_(chosen)))).one_or_none()


async def shareable(session: AsyncSession, call_id: UUID) -> AnyRow | None:
    """What decides whether a call may be shown to strangers."""
    statement = select(
        Call.contact_id,
        Call.is_public_demo,
        Call.erased_at.is_not(None).label("is_erased"),
        Call.state.in_(_FINISHED).label("is_finished"),
        may_name_an_address().label("may_name_an_address"),
        _agreement(Call.contact_id).exists().label("has_agreed"),
    )
    return (await session.execute(statement.where(Call.id == call_id))).one_or_none()


def _agreement(contact_id: InstrumentedAttribute[UUID | None] | UUID) -> Select[UUID]:
    return select(Consent.id).where(
        Consent.contact_id == contact_id,
        Consent.purpose == ConsentPurpose.PUBLIC_DEMO,
        Consent.withdrawn_at.is_(None),
    )


async def withdraw_unused_agreement(session: AsyncSession, contact_id: UUID) -> None:
    """Once none of the person's calls is shown, so a later one needs their word again."""
    shown = exists().where(Call.contact_id == contact_id, Call.is_public_demo)
    await session.execute(
        update(Consent)
        .where(Consent.id.in_(_agreement(contact_id)), ~shown)
        .values(withdrawn_at=func.now())
    )
