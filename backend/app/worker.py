"""Runs background jobs: `python -m app.worker`. Several may run at once."""

import asyncio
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


async def work(sessions: SessionFactory, kinds: Mapping[str, JobKind]) -> None:
    while True:
        try:
            await settle(sessions)
            if await run_next(sessions, kinds):
                continue
        except Exception as error:  # noqa: BLE001 - outlives a database restart
            log_failure("worker.failed", error)
        await asyncio.sleep(IDLE_SECONDS)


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
        except Exception as error:  # noqa: BLE001 - this runs before every job of every business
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
    log_event("worker.started")
    try:
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(reconcile_forever(sessions, agents, settings))
            if settings.purge_enabled:
                eraser = Eraser(all_actions(), settings.data_dir)
                tasks.create_task(purge_forever(sessions, eraser))
            await work(sessions, kinds)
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
