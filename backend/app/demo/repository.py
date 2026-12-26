from uuid import UUID

from sqlalchemy import ColumnElement, Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Call
from app.calls.selection import EXCLUSIVE, CallOutcome, exclusive_outcome, visible_to
from app.core.paging import AnyRow, PageRequest, Slice, paginate
from app.core.roles import Role
from app.evidence.models import FieldValue


def _public() -> list[ColumnElement[bool]]:
    """Finished calls marked public, whose contact agreed to a public demo and still does.

    Stricter than the demo login, which also shows our own testers' browser calls: they have no
    contact, so nobody's agreement is on record.
    """
    finished = [CallOutcome.COMPLETED, CallOutcome.ENDED_EARLY]
    return [
        *visible_to(Role.DEMO),
        Call.contact_id.is_not(None),
        Call.state.in_([state for outcome in finished for state in EXCLUSIVE[outcome]]),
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
