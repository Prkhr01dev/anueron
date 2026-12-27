"""Runs background jobs: `python -m app.worker`. Several may run at once."""

import asyncio
import signal
from collections.abc import Mapping
from contextlib import suppress

from app import models as _all_models  # noqa: F401 - foreign keys need every table loaded
from app.callers.jobs import CallerJobs
from app.calls import ending
from app.calls.incoming_reconciler import reconcile_forever
from app.calls.jobs import call_jobs
from app.core.config import load_settings
from app.core.db import create_engine, create_session_factory
from app.core.deps import SessionFactory
from app.core.logging import configure_logging, log_event, log_failure
from app.core.tenancy import across_businesses, acting_for
from app.evidence.jobs import EvidenceJobs
from app.jobs.runner import JobKind, run_next
from app.notifications import jobs as messages
from app.notifications.whatsapp import WhatsApp
from app.opt_outs.jobs import OptOutJobs
from app.privacy.erasure import Eraser
from app.privacy.purge import purge_forever
from app.quotes.jobs import quote_jobs
from app.registry import MATCH_ITEM, all_actions
from app.runs import dialing
from app.sarvam.agents import VoiceAgents
from app.sarvam.deps import connect_models
from app.sarvam.speech import SpeechToText
from app.themes.jobs import ThemeJobs

IDLE_SECONDS = 5
# Less than `stop_grace_period` in deploy/compose.yaml, after which the process is killed.
STOP_SECONDS = 25


async def work(
    sessions: SessionFactory, kinds: Mapping[str, JobKind], stopping: asyncio.Event, *, at_once: int
) -> None:
    """Until told to stop. It then takes no new job, and gives those that run time to finish.

    One cut off after that is taken up again when its lease ends, except a dialling (C6).
    """
    tasks = [asyncio.create_task(_settle_until(stopping, sessions))]
    tasks += [asyncio.create_task(_run_until(stopping, sessions, kinds)) for _ in range(at_once)]
    try:
        await stopping.wait()
        _, cut_off = await asyncio.wait(tasks, timeout=STOP_SECONDS)
        log_event("worker.stopped", cut_off=len(cut_off))
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def _run_until(
    stopping: asyncio.Event, sessions: SessionFactory, kinds: Mapping[str, JobKind]
) -> None:
    while not stopping.is_set():
        try:
            if await run_next(sessions, kinds):
                continue
        except Exception as error:  # noqa: BLE001 - outlives a database restart
            log_failure("worker.failed", error)
        await _pause(stopping)


async def _settle_until(stopping: asyncio.Event, sessions: SessionFactory) -> None:
    while not stopping.is_set():
        try:
            await settle(sessions)
        except Exception as error:  # noqa: BLE001 - outlives a database restart
            log_failure("worker.failed", error)
        await _pause(stopping)


async def _pause(stopping: asyncio.Event) -> None:
    with suppress(TimeoutError):
        await asyncio.wait_for(stopping.wait(), IDLE_SECONDS)


async def settle(sessions: SessionFactory) -> None:
    """Closes what was left open, in each business that has any."""
    async with sessions() as session, session.begin(), across_businesses(session):
        businesses = {*await ending.businesses_to_settle(session)}
        businesses |= {*await messages.businesses_to_settle(session)}
        businesses |= {*await dialing.businesses_to_settle(session)}
    for business_id in businesses:
        try:
            with acting_for(business_id):
                async with sessions() as session, session.begin():
                    await ending.settle_abandoned(session)
                    await messages.settle_unfinished(session)
                    await dialing.settle_dialling(session)
        except Exception as error:  # noqa: BLE001 - one business must not hold up the others
            log_failure("worker.settle_failed", error, business_id=business_id)


async def main() -> None:
    settings = load_settings()
    if settings.sarvam is None:
        raise SystemExit("The worker needs the SARVAM settings. See .env.example.")
    configure_logging()
    engine = create_engine(settings.database_url.get_secret_value())
    sessions = create_session_factory(engine)
    agents = VoiceAgents(settings.sarvam)
    speech = SpeechToText(settings.sarvam, settings.speech_model)
    models = connect_models(settings.sarvam, settings, sessions)
    evidence = EvidenceJobs(
        sessions, models, all_actions(), MATCH_ITEM, settings.evidence_threshold
    )
    whatsapp = WhatsApp(settings.whatsapp) if settings.whatsapp else None
    kinds = {
        **call_jobs(sessions, agents, speech, settings.data_dir),
        **OptOutJobs(sessions, models).kinds,
        **CallerJobs(sessions, models).kinds,
        **evidence.kinds,
        **dialing.Dialer(sessions, agents, settings).kinds,
        **quote_jobs(sessions, models),
        **ThemeJobs(sessions, models).kinds,
        **messages.message_jobs(sessions, settings, whatsapp),
    }
    stopping = asyncio.Event()
    # The first process of a container ignores this signal unless it asks for it.
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, stopping.set)
    log_event("worker.started", at_once=settings.worker_jobs)
    try:
        async with asyncio.TaskGroup() as tasks:
            watching = [tasks.create_task(reconcile_forever(sessions, agents, settings))]
            if settings.purge_enabled:
                eraser = Eraser(all_actions(), settings.data_dir)
                watching.append(tasks.create_task(purge_forever(sessions, eraser)))
            await work(sessions, kinds, stopping, at_once=settings.worker_jobs)
            for task in watching:
                task.cancel()
    finally:
        await agents.aclose()
        await speech.aclose()
        await models.aclose()
        if whatsapp:
            await whatsapp.aclose()
        await engine.dispose()


if __name__ == "__main__":
    with suppress(KeyboardInterrupt):
        asyncio.run(main())
