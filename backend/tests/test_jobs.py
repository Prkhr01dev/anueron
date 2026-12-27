import asyncio
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session as DbSession

from app.core.deps import SessionFactory
from app.core.external import ExternalFailure, NotYet, OutOfCredits, TryAgainLater
from app.core.ids import new_id
from app.core.tenancy import acting_for
from app.jobs import runner
from app.jobs.models import Job, JobStatus
from app.jobs.queue import enqueue
from app.jobs.runner import JobKind, run_next
from tests.conftest import BUSINESS_ID

QUEUED, RUNNING, DONE, FAILED = JobStatus


class Work:
    """A job that fails with the given errors, then succeeds."""

    def __init__(self, *errors: Exception) -> None:
        self.errors = list(errors)
        self.ran: list[UUID] = []

    async def __call__(self, subject_id: UUID) -> None:
        self.ran.append(subject_id)
        if self.errors:
            raise self.errors.pop(0)


def add(db: DbSession, kind: str = "work", **values: object) -> UUID:
    job = Job(kind=kind, subject_id=new_id(), **values)
    db.add(job)
    db.commit()
    return job.id


def read(db: DbSession, job_id: UUID) -> Job:
    db.expire_all()
    job = db.get_one(Job, job_id)
    db.expunge(job)
    db.rollback()
    return job


def make_due(db: DbSession) -> None:
    db.execute(update(Job).values(run_after=datetime.now(UTC)))
    db.commit()


def test_a_job_runs_once(db: DbSession, session_factory: SessionFactory) -> None:
    job_id, work = add(db), Work()
    kinds = {"work": JobKind(work, attempts=2)}
    assert asyncio.run(run_next(session_factory, kinds))
    assert not asyncio.run(run_next(session_factory, kinds))
    job = read(db, job_id)
    assert (job.status, job.attempts, job.leased_until, len(work.ran)) == (DONE, 1, None, 1)


def test_asking_twice_adds_one_job(db: DbSession, session_factory: SessionFactory) -> None:
    async def ask_twice() -> None:
        with acting_for(BUSINESS_ID):
            async with session_factory() as session, session.begin():
                for _ in range(2):
                    await enqueue(session, "work", subject)

    subject = new_id()
    asyncio.run(ask_twice())
    assert db.scalars(select(Job.subject_id)).all() == [subject]


def test_two_workers_never_take_the_same_job(
    db: DbSession, session_factory: SessionFactory
) -> None:
    for _ in range(5):
        add(db)
    work = Work()

    async def compete() -> list[bool]:
        kinds = {"work": JobKind(work, attempts=2)}
        return await asyncio.gather(*(run_next(session_factory, kinds) for _ in range(8)))

    assert sum(asyncio.run(compete())) == 5
    assert len(set(work.ran)) == len(work.ran) == 5


def test_a_temporary_failure_waits_longer_each_time(
    db: DbSession, session_factory: SessionFactory
) -> None:
    job_id = add(db)
    kinds = {"work": JobKind(Work(*[TryAgainLater("busy")] * 3), attempts=3)}
    for attempt, minutes in ((1, 1), (2, 2)):
        now = datetime.now(UTC)
        assert asyncio.run(run_next(session_factory, kinds))
        job = read(db, job_id)
        assert (job.status, job.attempts, job.error) == (QUEUED, attempt, "busy")
        wait = (job.run_after - now) / timedelta(minutes=minutes)
        assert 0.79 < wait < 1.25
        assert not asyncio.run(run_next(session_factory, kinds))
        make_due(db)
    asyncio.run(run_next(session_factory, kinds))
    job = read(db, job_id)
    assert (job.status, job.attempts, job.error) == (FAILED, 3, "busy")


def test_a_requested_wait_is_honoured(db: DbSession, session_factory: SessionFactory) -> None:
    job_id = add(db)
    kinds = {"work": JobKind(Work(TryAgainLater("busy", retry_after=900)), attempts=3)}
    asyncio.run(run_next(session_factory, kinds))
    assert read(db, job_id).run_after > datetime.now(UTC) + timedelta(minutes=14)


@pytest.mark.parametrize(
    ("error", "code"),
    [(ExternalFailure("bad_file"), "bad_file"), (ValueError("private text"), "unexpected")],
)
def test_other_failures_are_final(
    db: DbSession,
    session_factory: SessionFactory,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    code: str,
) -> None:
    job_id = add(db)
    asyncio.run(run_next(session_factory, {"work": JobKind(Work(error), attempts=3)}))
    job = read(db, job_id)
    assert (job.status, job.error) == (FAILED, code)
    assert "private text" not in caplog.text


def test_without_credits_only_paid_jobs_pause(
    db: DbSession, session_factory: SessionFactory
) -> None:
    first, second, free = add(db, "paid"), add(db, "paid"), add(db, "free")
    paid = Work(OutOfCredits("sarvam_402"))
    kinds = {"paid": JobKind(paid, attempts=1, paid=True), "free": JobKind(Work(), attempts=1)}
    while asyncio.run(run_next(session_factory, kinds)):
        pass
    assert len(paid.ran) == 1
    assert read(db, free).status is DONE
    resumes = datetime.now(UTC) + timedelta(minutes=14)
    for job in (read(db, first), read(db, second)):
        assert (job.status, job.attempts, job.error) == (QUEUED, 0, "sarvam_402")
        assert job.run_after > resumes
    make_due(db)
    while asyncio.run(run_next(session_factory, kinds)):
        pass
    assert read(db, first).status is read(db, second).status is DONE


def test_a_free_job_without_credits_also_waits(
    db: DbSession, session_factory: SessionFactory
) -> None:
    job_id, work = add(db), Work(OutOfCredits("sarvam_402"))
    kinds = {"work": JobKind(work, attempts=1)}
    assert asyncio.run(run_next(session_factory, kinds))
    assert not asyncio.run(run_next(session_factory, kinds))
    assert read(db, job_id).run_after > datetime.now(UTC) + timedelta(minutes=14)


def test_an_absurd_requested_wait_is_shortened(
    db: DbSession, session_factory: SessionFactory
) -> None:
    job_id = add(db)
    kinds = {"work": JobKind(Work(TryAgainLater("busy", retry_after=1e300)), attempts=3)}
    asyncio.run(run_next(session_factory, kinds))
    assert read(db, job_id).run_after < datetime.now(UTC) + timedelta(hours=2)


def test_the_worker_alone_knows_every_table() -> None:
    """In a new process, because the tests themselves import every model."""
    code = "import app.worker; from app.core.db import Base; Base.metadata.sorted_tables"
    subprocess.run([sys.executable, "-c", code], check=True)  # noqa: S603 - fixed command


def test_a_dead_workers_job_is_taken_over(db: DbSession, session_factory: SessionFactory) -> None:
    ago = datetime.now(UTC) - timedelta(seconds=1)
    ahead = datetime.now(UTC) + timedelta(minutes=5)
    lost = add(db, status=RUNNING, attempts=1, leased_until=ago)
    last = add(db, status=RUNNING, attempts=2, leased_until=ago)
    held = add(db, status=RUNNING, attempts=1, leased_until=ahead)
    work = Work()
    while asyncio.run(run_next(session_factory, {"work": JobKind(work, attempts=2)})):
        pass
    assert (read(db, lost).status, read(db, lost).attempts) == (DONE, 2)
    assert (read(db, last).status, read(db, last).error) == (FAILED, "worker_stopped")
    assert read(db, held).status is RUNNING
    assert len(work.ran) == 1


def test_a_slow_worker_cannot_overwrite_the_next_one(
    db: DbSession, session_factory: SessionFactory
) -> None:
    job_id = add(db)

    async def loses_its_lease(_: UUID) -> None:
        db.execute(update(Job).values(attempts=2))
        db.commit()

    asyncio.run(run_next(session_factory, {"work": JobKind(loses_its_lease, attempts=3)}))
    assert read(db, job_id).status is RUNNING


def test_a_job_that_hangs_is_stopped(
    db: DbSession, session_factory: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    async def hang(_: UUID) -> None:
        await asyncio.sleep(60)

    monkeypatch.setattr(runner, "TIME_LIMIT", timedelta(seconds=0.1))
    job_id = add(db)
    asyncio.run(run_next(session_factory, {"work": JobKind(hang, attempts=3)}))
    job = read(db, job_id)
    assert (job.status, job.error) == (QUEUED, "job_timeout")


def test_a_job_told_to_wait_keeps_its_only_attempt(
    db: DbSession, session_factory: SessionFactory
) -> None:
    until = datetime.now(UTC) + timedelta(hours=1)
    job_id, work = add(db), Work(NotYet("too_early", until), NotYet("too_early", until))
    kinds = {"work": JobKind(work, attempts=1)}
    for _ in range(2):
        assert asyncio.run(run_next(session_factory, kinds))
        assert not asyncio.run(run_next(session_factory, kinds))
        job = read(db, job_id)
        assert (job.status, job.attempts, job.run_after) == (QUEUED, 0, until)
        make_due(db)
    assert asyncio.run(run_next(session_factory, kinds))
    assert read(db, job_id).status is DONE
