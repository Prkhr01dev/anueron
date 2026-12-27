"""Jobs in PostgreSQL: created with the change that needs them, claimed by one worker at a time."""

from collections.abc import Collection, Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import ColumnElement, Select, and_, exists, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.jobs.models import Job, JobStatus

# Extra work on a call. Its results are complete without it, so it holds nothing up and is no
# problem that a person must look at.
SIDE_JOBS = ("embed", "find_name")

Subjects = Collection[UUID] | Select[UUID]


async def enqueue(session: AsyncSession, kind: str, subject_id: UUID) -> None:
    """Joins the caller's transaction. Asking again for the same work changes nothing."""
    job = insert(Job).values(kind=kind, subject_id=subject_id)
    await session.execute(job.on_conflict_do_nothing())


def _is_due(now: datetime, kinds: Collection[str]) -> ColumnElement[bool]:
    """Of these kinds. After a rollback, a job of a newer release waits until that one is back."""
    due = or_(
        and_(Job.status == JobStatus.QUEUED, Job.run_after <= now),
        and_(Job.status == JobStatus.RUNNING, Job.leased_until < now),
    )
    return and_(Job.kind.in_(kinds), due)


async def waiting_businesses(session: AsyncSession, kinds: Collection[str]) -> Sequence[UUID]:
    """Across businesses: those with a due job."""
    statement = select(Job.business_id).where(_is_due(datetime.now(UTC), kinds)).distinct()
    return (await session.scalars(statement)).all()


async def claim(session: AsyncSession, kinds: Collection[str], lease: timedelta) -> Job | None:
    """The oldest due job. Its attempt number shows later whether the claim still stands."""
    now = datetime.now(UTC)
    oldest = select(Job).where(_is_due(now, kinds)).order_by(Job.run_after).limit(1)
    job = await session.scalar(oldest.with_for_update(skip_locked=True))
    if job:
        job.status = JobStatus.RUNNING
        job.attempts += 1
        job.leased_until = now + lease
    return job


async def release(session: AsyncSession, claimed: Job, **outcome: object) -> None:
    """Does nothing if the lease ran out and another worker took the job."""
    await session.execute(
        update(Job)
        .where(
            Job.id == claimed.id,
            Job.status == JobStatus.RUNNING,
            Job.attempts == claimed.attempts,
        )
        .values(leased_until=None, last_run_at=datetime.now(UTC), **outcome)
    )


async def postpone(
    session: AsyncSession, kinds: Collection[str], until: datetime, reason: str
) -> None:
    """Of one business. The next paid job of another finds out for itself, and also waits."""
    await session.execute(
        update(Job)
        .where(Job.kind.in_(kinds), Job.status == JobStatus.QUEUED, Job.run_after < until)
        .values(run_after=until, error=reason)
    )


async def failed_job(session: AsyncSession, subject_id: UUID) -> Job | None:
    return next(iter(await failed_jobs(session, [subject_id])), None)


async def failed_jobs(session: AsyncSession, subjects: Subjects) -> Sequence[Job]:
    """Jobs that nothing will try again."""
    statement = select(Job).where(
        Job.subject_id.in_(subjects),
        Job.status == JobStatus.FAILED,
        Job.kind.not_in(SIDE_JOBS),
    )
    return (await session.scalars(statement)).all()


async def waiting_jobs(
    session: AsyncSession, subjects: Subjects, reasons: Collection[str]
) -> Sequence[Job]:
    """Jobs that wait for one of these reasons and go on by themselves."""
    statement = select(Job).where(
        Job.subject_id.in_(subjects),
        Job.status == JobStatus.QUEUED,
        Job.error.in_(reasons),
        Job.kind.not_in(SIDE_JOBS),
    )
    return (await session.scalars(statement)).all()


async def has_open_jobs(session: AsyncSession, subjects: Subjects) -> bool:
    open_job = exists().where(
        Job.subject_id.in_(subjects),
        Job.status.in_([JobStatus.QUEUED, JobStatus.RUNNING]),
        Job.kind.not_in(SIDE_JOBS),
    )
    return bool(await session.scalar(select(open_job)))
