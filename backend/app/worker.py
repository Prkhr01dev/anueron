"""Runs background jobs: `python -m app.worker`. Several may run at once."""

import asyncio
from collections.abc import Mapping
from contextlib import suppress

from app import models as _all_models  # noqa: F401 - foreign keys need every table loaded
from app.calls.ending import settle_abandoned
from app.calls.incoming_reconciler import reconcile_forever
from app.calls.jobs import call_jobs
from app.core.config import load_settings
from app.core.db import create_engine, create_session_factory
from app.core.deps import SessionFactory
from app.core.logging import configure_logging, log_event, log_failure
from app.evidence.jobs import EvidenceJobs
from app.jobs.runner import JobKind, run_next
from app.notifications.jobs import message_jobs, settle_unfinished
from app.notifications.whatsapp import WhatsApp
from app.registry import MATCH_ITEM, all_actions
from app.sarvam.agents import VoiceAgents
from app.sarvam.chat import LanguageModels
from app.sarvam.speech import SpeechToText
from app.sarvam.usage import Spending

IDLE_SECONDS = 5


async def work(sessions: SessionFactory, kinds: Mapping[str, JobKind]) -> None:
    while True:
        try:
            async with sessions() as session, session.begin():
                await settle_abandoned(session)
                await settle_unfinished(session)
            if await run_next(sessions, kinds):
                continue
        except Exception as error:  # noqa: BLE001 - outlives a database restart
            log_failure("worker.failed", error)
        await asyncio.sleep(IDLE_SECONDS)


async def main() -> None:
    settings = load_settings()
    if settings.sarvam is None:
        raise SystemExit("The worker needs the SARVAM settings. See .env.example.")
    configure_logging()
    engine = create_engine(settings.database_url.get_secret_value())
    sessions = create_session_factory(engine)
    agents = VoiceAgents(settings.sarvam)
    speech = SpeechToText(settings.sarvam, settings.speech_model)
    models = LanguageModels(
        settings.sarvam,
        Spending(sessions, settings.spend_cap_paise),
        chat_model=settings.chat_model,
        decision_model=settings.decision_model,
    )
    evidence = EvidenceJobs(
        sessions, models, all_actions(), MATCH_ITEM, settings.evidence_threshold
    )
    whatsapp = WhatsApp(settings.whatsapp) if settings.whatsapp else None
    kinds = {
        **call_jobs(sessions, agents, speech, settings.data_dir),
        **evidence.kinds,
        **message_jobs(sessions, settings, whatsapp),
    }
    log_event("worker.started")
    try:
        async with asyncio.TaskGroup() as tasks:
            tasks.create_task(reconcile_forever(sessions, agents, settings))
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
