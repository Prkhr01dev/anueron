"""Jobs in PostgreSQL: created with the change that needs them, claimed by one worker at a time."""

from collections.abc import Collection, Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import Select, and_, exists, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.jobs.models import Job, JobStatus

Subjects = Collection[UUID] | Select[UUID]


async def enqueue(session: AsyncSession, kind: str, subject_id: UUID) -> None:
    """Joins the caller's transaction. Asking again for the same work changes nothing."""
    job = insert(Job).values(kind=kind, subject_id=subject_id)
    await session.execute(job.on_conflict_do_nothing())


async def claim(session: AsyncSession, lease: timedelta) -> Job | None:
    """The oldest due job. Its attempt number shows later whether the claim still stands."""
    now = datetime.now(UTC)
    due = or_(
        and_(Job.status == JobStatus.QUEUED, Job.run_after <= now),
        and_(Job.status == JobStatus.RUNNING, Job.leased_until < now),
    )
    job = await session.scalar(
        select(Job).where(due).order_by(Job.run_after).limit(1).with_for_update(skip_locked=True)
    )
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


async def postpone(session: AsyncSession, kinds: Collection[str], until: datetime) -> None:
    await session.execute(
        update(Job)
        .where(Job.kind.in_(kinds), Job.status == JobStatus.QUEUED, Job.run_after < until)
        .values(run_after=until)
    )


async def failed_job(session: AsyncSession, subject_id: UUID) -> Job | None:
    return next(iter(await failed_jobs(session, [subject_id])), None)


async def failed_jobs(session: AsyncSession, subjects: Subjects) -> Sequence[Job]:
    """Jobs that nothing will try again."""
    statement = select(Job).where(Job.subject_id.in_(subjects), Job.status == JobStatus.FAILED)
    return (await session.scalars(statement)).all()


async def has_open_jobs(session: AsyncSession, subjects: Subjects) -> bool:
    open_job = exists().where(
        Job.subject_id.in_(subjects), Job.status.in_([JobStatus.QUEUED, JobStatus.RUNNING])
    )
    return bool(await session.scalar(select(open_job)))
