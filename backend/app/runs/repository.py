from collections.abc import Collection, Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import ColumnElement, Select, and_, case, exists, func, literal, or_, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.conditions import opt_out_unknown
from app.calls.ending import FETCH_RECORDING
from app.calls.jobs import FIND_OPT_OUT, TRANSCRIBE
from app.calls.models import (
    OPEN_STATES,
    Call,
    CallSource,
    CallState,
    Direction,
    NotCalled,
    Run,
    RunPerson,
)
from app.contacts.models import ConsentPurpose, Contact
from app.contacts.repository import agreed_to, is_suppressed, matching
from app.core.paging import AnyRow, PageRequest, Slice, paginate
from app.jobs.models import Job, JobStatus
from app.playbooks.models import Playbook, PlaybookVersion
from app.runs.gate import EarlierCall
from app.runs.schemas import Audience, Exclusion

_NOT_MADE = (CallState.QUEUED, CallState.CANCELLED)
_REACHED = (
    CallState.IN_PROGRESS,
    CallState.PROCESSING,
    CallState.COMPLETED,
    CallState.ENDED_EARLY,
)
# A browser call that never connected leaves its person waiting, as if nobody had tried.
_COUNTS = or_(Call.source == CallSource.PHONE, Call.state != CallState.CANCELLED)


def _in_open_run() -> ColumnElement[bool]:
    has_open_call = exists().where(
        Call.contact_id == Contact.id, Call.run_id.is_not(None), Call.state.in_(OPEN_STATES)
    )
    called = exists().where(
        Call.run_id == RunPerson.run_id, Call.contact_id == RunPerson.contact_id, _COUNTS
    )
    is_waiting = exists().where(
        RunPerson.contact_id == Contact.id,
        Run.id == RunPerson.run_id,
        Run.stopped_at.is_(None),
        Run.source == CallSource.BROWSER,
        ~called,
    )
    return or_(has_open_call, is_waiting)


async def audience(session: AsyncSession, chosen: Audience) -> Sequence[AnyRow]:
    """Everyone the owner asked for. `exclusion` is null for those who can be called."""
    exclusion = case(
        (is_suppressed, Exclusion.SUPPRESSED.value),
        (~agreed_to(ConsentPurpose.AI_CALL), Exclusion.NO_CONSENT.value),
        (_in_open_run(), Exclusion.IN_OPEN_RUN.value),
    )
    statement = select(
        Contact.id, Contact.name, Contact.kind, Contact.phone_last4, exclusion.label("exclusion")
    ).where(*matching(chosen.kind, chosen.q))
    if chosen.contact_ids:
        statement = statement.where(Contact.id.in_(chosen.contact_ids))
    return (await session.execute(statement.order_by(Contact.id))).all()


async def runs(session: AsyncSession, page: PageRequest) -> Slice[AnyRow]:
    return await paginate(session, _runs(), Run.id, page)


async def run(session: AsyncSession, run_id: UUID) -> AnyRow | None:
    return (await session.execute(_runs().where(Run.id == run_id))).one_or_none()


def _runs() -> Select[*tuple[object, ...]]:
    return (
        select(
            Run.id,
            Playbook.id.label("playbook_id"),
            PlaybookVersion.spec["name"].astext.label("playbook"),
            PlaybookVersion.version.label("playbook_version"),
            Run.source,
            Run.message,
            Run.created_at,
            Run.stopped_at,
        )
        .join(PlaybookVersion, PlaybookVersion.id == Run.playbook_version_id)
        .join(Playbook, Playbook.id == PlaybookVersion.playbook_id)
    )


async def counts(session: AsyncSession, run_ids: Collection[UUID]) -> Sequence[AnyRow]:
    """People of each run by the state of their latest call."""
    latest = _latest_calls().where(Call.run_id.in_(run_ids)).subquery()
    each = (
        select(RunPerson.run_id, _state_of(latest.c.state).label("state"))
        .join(Contact, Contact.id == RunPerson.contact_id)
        .join(Run, Run.id == RunPerson.run_id)
        .outerjoin(
            latest,
            and_(latest.c.run_id == RunPerson.run_id, latest.c.contact_id == RunPerson.contact_id),
        )
        .where(RunPerson.run_id.in_(run_ids))
        .subquery()
    )
    statement = (
        select(each.c.run_id, each.c.state, func.count().label("count"))
        .group_by(each.c.run_id, each.c.state)
        .order_by(each.c.run_id, each.c.state)
    )
    return (await session.execute(statement)).all()


def _state_of(latest: ColumnElement[CallState]) -> ColumnElement[CallState | None]:
    """Someone nobody called yet, and nobody may call any more, is cancelled as in a phone run."""
    may_not = or_(Run.stopped_at.is_not(None), is_suppressed, ~agreed_to(ConsentPurpose.AI_CALL))
    cancelled = literal(CallState.CANCELLED, Call.state.type)
    return case((latest.is_not(None), latest), (may_not, cancelled))


async def people(session: AsyncSession, run_id: UUID, page: PageRequest) -> Slice[AnyRow]:
    return await paginate(session, _people(run_id), Contact.id, page)


async def person(session: AsyncSession, run_id: UUID, contact_id: UUID) -> AnyRow | None:
    statement = _people(run_id).where(Contact.id == contact_id)
    return (await session.execute(statement)).one_or_none()


def _latest_calls() -> Select[*tuple[object, ...]]:
    return (
        select(Call.id, Call.run_id, Call.contact_id, Call.state, Call.refusal)
        .ext(distinct_on(Call.run_id, Call.contact_id))
        .where(_COUNTS)
        .order_by(Call.run_id, Call.contact_id, Call.id.desc())
    )


def _people(run_id: UUID) -> Select[*tuple[object, ...]]:
    """Each person with everything the gate asks about them."""
    latest = _latest_calls().where(Call.run_id == run_id).subquery()
    theirs = and_(Call.run_id == run_id, Call.contact_id == Contact.id)
    attempts = select(func.count()).where(theirs, Call.state.not_in(_NOT_MADE)).scalar_subquery()
    return (
        select(
            Contact.id,
            Contact.name,
            Contact.kind,
            Contact.phone_last4,
            Contact.phone_encrypted,
            Contact.phone_hash,
            latest.c.id.label("call_id"),
            _state_of(latest.c.state).label("state"),
            latest.c.refusal,
            Run.source,
            Run.playbook_version_id,
            Run.message,
            Run.stopped_at.is_not(None).label("run_is_stopped"),
            is_suppressed.label("is_suppressed"),
            agreed_to(ConsentPurpose.AI_CALL).label("has_consent"),
            exists().where(theirs, Call.state.in_(_REACHED)).label("was_reached"),
            attempts.label("attempts"),
        )
        .join(RunPerson, RunPerson.contact_id == Contact.id)
        .join(Run, Run.id == RunPerson.run_id)
        .outerjoin(latest, latest.c.contact_id == Contact.id)
        .where(RunPerson.run_id == run_id)
    )


async def lock_run(session: AsyncSession, run_id: UUID) -> Run | None:
    return await session.get(Run, run_id, with_for_update=True)


async def cancel_queued(session: AsyncSession, run_id: UUID) -> None:
    """A call the worker has just begun to dial is no longer queued, and goes on."""
    await session.execute(
        update(Call)
        .where(Call.run_id == run_id, Call.state == CallState.QUEUED)
        .values(state=CallState.CANCELLED, refusal=NotCalled.STOPPED, cost_paise=0, nonce_hash=None)
    )


async def calls_ringing(session: AsyncSession, since: datetime) -> int:
    """Across businesses. An old call without a result no longer counts as going on."""
    statement = select(func.count()).where(
        Call.source == CallSource.PHONE,
        Call.direction == Direction.OUTBOUND,
        Call.state.in_([CallState.DIALING, CallState.DIAL_UNKNOWN]),
        Call.started_at > since,
    )
    return await session.scalar(statement) or 0


async def phone_hash(session: AsyncSession, contact_id: UUID) -> bytes:
    return (await session.scalars(select(Contact.phone_hash).where(Contact.id == contact_id))).one()


async def earlier_call(session: AsyncSession, phone_hash: bytes) -> EarlierCall | None:
    """Across businesses: whether a phone call with this number still has to be read."""
    goes_on = or_(
        Call.state.in_([CallState.DIALING, CallState.DIAL_UNKNOWN, CallState.IN_PROGRESS]),
        # Names one column, as this role may not read them all.
        select(Job.id)
        .where(
            Job.subject_id == Call.id,
            Job.kind.in_([FETCH_RECORDING, TRANSCRIBE, FIND_OPT_OUT]),
            Job.status.in_([JobStatus.QUEUED, JobStatus.RUNNING]),
        )
        .exists(),
    )
    statement = (
        select(goes_on)
        .join(Contact, Contact.id == Call.contact_id)
        .where(Contact.phone_hash == phone_hash, opt_out_unknown)
    )
    found = (await session.scalars(statement)).all()
    if not found:
        return None
    return EarlierCall.BEING_READ if all(found) else EarlierCall.UNREADABLE


async def lock_without_job(session: AsyncSession, kind: str) -> Sequence[Call]:
    """Calls whose dialling is over, but which hold no answer from Sarvam."""
    statement = select(Call).join(Job, _job_of_call(kind)).where(_is_left_open())
    return (await session.scalars(statement.with_for_update(of=Call, skip_locked=True))).all()


async def businesses_without_job(session: AsyncSession, kind: str) -> Sequence[UUID]:
    """Across businesses."""
    statement = select(Call.business_id).join(Job, _job_of_call(kind)).where(_is_left_open())
    return (await session.scalars(statement.distinct())).all()


def _job_of_call(kind: str) -> ColumnElement[bool]:
    return and_(Job.subject_id == Call.id, Job.kind == kind)


def _is_left_open() -> ColumnElement[bool]:
    return and_(
        Job.status.in_([JobStatus.DONE, JobStatus.FAILED]),
        Call.source == CallSource.PHONE,
        or_(
            Call.state == CallState.QUEUED,
            and_(Call.state == CallState.DIALING, Call.provider_attempt_id.is_(None)),
        ),
    )
