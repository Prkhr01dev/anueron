"""Runs background jobs: `python -m app.worker`. Several may run at once."""

import asyncio
from collections.abc import Mapping
from contextlib import suppress

from app import models as _all_models  # noqa: F401 - foreign keys need every table loaded
from app.calls.ending import settle_abandoned
from app.calls.jobs import call_jobs
from app.core.config import load_settings
from app.core.db import create_engine, create_session_factory
from app.core.deps import SessionFactory
from app.core.logging import configure_logging, log_event, log_failure
from app.jobs.runner import JobKind, run_next
from app.sarvam.agents import VoiceAgents
from app.sarvam.speech import SpeechToText

IDLE_SECONDS = 5


async def work(sessions: SessionFactory, kinds: Mapping[str, JobKind]) -> None:
    while True:
        try:
            async with sessions() as session, session.begin():
                await settle_abandoned(session)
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
    log_event("worker.started")
    try:
        await work(sessions, call_jobs(sessions, agents, speech, settings.data_dir))
    finally:
        await agents.aclose()
        await speech.aclose()
        await engine.dispose()


if __name__ == "__main__":
    with suppress(KeyboardInterrupt):
        asyncio.run(main())
