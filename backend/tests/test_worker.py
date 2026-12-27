import asyncio
from collections.abc import Awaitable
from uuid import UUID

import pytest
from sqlalchemy.orm import Session as DbSession

from app import worker
from app.core.deps import SessionFactory
from app.jobs.models import JobStatus
from app.jobs.runner import JobKind
from tests.test_jobs import add, read


async def _within(seconds: float, done: Awaitable[object]) -> None:
    async with asyncio.timeout(seconds):
        await done


def test_a_slow_job_does_not_hold_up_the_others(
    db: DbSession, session_factory: SessionFactory
) -> None:
    ids = [add(db) for _ in range(3)]
    stopping, together = asyncio.Event(), asyncio.Barrier(3)

    async def job(_: UUID) -> None:
        # Nobody passes before all three are here.
        await together.wait()
        stopping.set()

    kinds = {"work": JobKind(job, attempts=1)}
    asyncio.run(_within(10, worker.work(session_factory, kinds, stopping, at_once=3)))
    assert {read(db, job_id).status for job_id in ids} == {JobStatus.DONE}


def test_a_stop_finishes_what_runs_and_starts_nothing_new(
    db: DbSession, session_factory: SessionFactory
) -> None:
    ids = [add(db), add(db)]
    stopping = asyncio.Event()

    async def job(_: UUID) -> None:
        stopping.set()
        await asyncio.sleep(0.2)

    kinds = {"work": JobKind(job, attempts=1)}
    asyncio.run(_within(10, worker.work(session_factory, kinds, stopping, at_once=1)))
    assert sorted(read(db, job_id).status for job_id in ids) == [JobStatus.DONE, JobStatus.QUEUED]


def test_a_stop_does_not_wait_for_ever(
    db: DbSession, session_factory: SessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    job_id, stopping = add(db), asyncio.Event()
    monkeypatch.setattr(worker, "STOP_SECONDS", 0.1)

    async def hang(_: UUID) -> None:
        stopping.set()
        await asyncio.Event().wait()

    kinds = {"work": JobKind(hang, attempts=2)}
    asyncio.run(_within(10, worker.work(session_factory, kinds, stopping, at_once=1)))
    job = read(db, job_id)
    # Its lease still stands, so it runs again only when nobody can still be at it.
    assert job.status is JobStatus.RUNNING
    assert job.leased_until is not None


def test_a_job_of_another_release_waits_and_blocks_nothing(
    db: DbSession, session_factory: SessionFactory
) -> None:
    unknown, known = add(db, kind="of_a_newer_release"), add(db)
    stopping = asyncio.Event()

    async def job(_: UUID) -> None:
        stopping.set()

    kinds = {"work": JobKind(job, attempts=1)}
    asyncio.run(_within(10, worker.work(session_factory, kinds, stopping, at_once=1)))
    assert read(db, known).status is JobStatus.DONE
    job_left = read(db, unknown)
    assert (job_left.status, job_left.attempts) == (JobStatus.QUEUED, 0)
