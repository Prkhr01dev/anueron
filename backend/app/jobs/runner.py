import asyncio
import random
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.core.deps import SessionFactory
from app.core.external import ExternalFailure, NotYet, OutOfCredits, TryAgainLater
from app.core.logging import log_event, log_failure
from app.core.tenancy import across_businesses, acting_for
from app.jobs import queue
from app.jobs.models import Job, JobStatus

TIME_LIMIT = timedelta(minutes=14)
# Longer than any job may run, so a second worker never repeats work still in progress.
LEASE = TIME_LIMIT + timedelta(minutes=1)
CREDIT_PAUSE = timedelta(minutes=15)
_FIRST_WAIT_SECONDS, _LONGEST_WAIT_SECONDS = 60, 3600


@dataclass(frozen=True)
class JobKind:
    run: Callable[[UUID], Awaitable[None]]
    """Takes the subject's ID. It may run twice, so it must replace its earlier output."""
    attempts: int
    paid: bool = False


async def run_next(sessions: SessionFactory, kinds: Mapping[str, JobKind]) -> bool:
    """Runs one due job, for its own business only. False when there is none."""
    async with sessions() as session, session.begin(), across_businesses(session):
        waiting = list(await queue.waiting_businesses(session, kinds))
    # Everyone gets an equal chance, so one long queue cannot hold up the others.
    random.shuffle(waiting)
    for business_id in waiting:
        with acting_for(business_id):
            if await _run_next_of_business(sessions, kinds):
                return True
    return False


async def _run_next_of_business(sessions: SessionFactory, kinds: Mapping[str, JobKind]) -> bool:
    async with sessions() as session, session.begin():
        job = await queue.claim(session, kinds, LEASE)
    if job is None:
        return False
    kind = kinds[job.kind]
    failure = await _run(job, kind)
    async with sessions() as session, session.begin():
        match failure:
            case None:
                await queue.release(session, job, status=JobStatus.DONE, error=None)
            case NotYet():
                # Nothing was tried, so the job keeps its attempt.
                again = {"status": JobStatus.QUEUED, "attempts": job.attempts - 1}
                await queue.release(
                    session, job, **again, run_after=failure.until, error=failure.code
                )
            case OutOfCredits():
                # Not this job's fault, so it keeps its attempt.
                resumes = datetime.now(UTC) + CREDIT_PAUSE
                again = {"status": JobStatus.QUEUED, "attempts": job.attempts - 1}
                await queue.release(session, job, **again, run_after=resumes, error=failure.code)
                paid = [name for name, each in kinds.items() if each.paid]
                await queue.postpone(session, paid, resumes, failure.code)
            case TryAgainLater() if job.attempts < kind.attempts:
                after = datetime.now(UTC) + _wait(job.attempts, failure.retry_after)
                await queue.release(
                    session, job, status=JobStatus.QUEUED, run_after=after, error=failure.code
                )
            case _:
                await queue.release(session, job, status=JobStatus.FAILED, error=failure.code)
    result = failure.code if failure else "done"
    log_event("job.ran", job_id=job.id, kind=job.kind, attempt=job.attempts, result=result)
    return True


async def _run(job: Job, kind: JobKind) -> ExternalFailure | None:
    if job.attempts > kind.attempts:
        return ExternalFailure("worker_stopped")
    try:
        async with asyncio.timeout(TIME_LIMIT.total_seconds()):
            await kind.run(job.subject_id)
    except ExternalFailure as failure:
        return failure
    except TimeoutError:
        return TryAgainLater("job_timeout")
    except Exception as error:  # noqa: BLE001 - one broken job must not stop the others
        log_failure("job.broke", error, job_id=job.id)
        return ExternalFailure("unexpected")
    return None


def _wait(attempt: int, asked_seconds: float) -> timedelta:
    """1, 2, 4, 8 then 16 minutes. The jitter keeps jobs that failed together apart."""
    seconds = _FIRST_WAIT_SECONDS * 2 ** (attempt - 1) * random.uniform(0.8, 1.2)  # noqa: S311 - not a secret
    return timedelta(seconds=max(seconds, min(asked_seconds, _LONGEST_WAIT_SECONDS)))
