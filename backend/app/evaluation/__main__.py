"""`make eval`: measures saved calls against their persona cards (FR-15, PRD 10)."""

import argparse
import asyncio
from collections.abc import Mapping
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPO_ROOT, load_settings
from app.core.db import create_engine, create_session_factory
from app.core.deps import SessionFactory
from app.core.tenancy import across_businesses, acting_for
from app.evaluation import consultant, saved
from app.evaluation.inputs import REPORT, Inputs, Refused, read_inputs
from app.evaluation.report import Results, write
from app.evaluation.score import score
from app.identity.repository import only_business


async def evaluate(sessions: SessionFactory, folder: Path) -> Path:
    """For the business in force. Replaces the report only when everything could be measured."""
    inputs = read_inputs(folder)
    asked = {name: consultant.measured(folder, name) for name in consultant.ROUNDS}
    async with sessions() as session, session.begin():
        read_only = {"isolation_level": "REPEATABLE READ", "postgresql_readonly": True}
        await session.connection(execution_options=read_only)
        results = await _measure(session, inputs, asked)
    report = folder / REPORT
    report.write_text(write(results))
    return report


async def _measure(
    session: AsyncSession, inputs: Inputs, asked: Mapping[str, consultant.Measured | str]
) -> Results:
    scores = {}
    for name, persona in inputs.personas.items():
        call_id = inputs.calls.get(name)
        call = await saved.saved_call(session, name, call_id) if call_id else None
        scores[name] = score(name, persona, call)
    return Results(
        inputs=inputs,
        scores=scores,
        playbooks={name: persona.playbook for name, persona in inputs.personas.items()},
        unapproved_changes=await saved.unapproved_changes(session),
        versions=await saved.versions(session, inputs.calls.values()),
        consultant=asked,
    )


async def _only_business(sessions: SessionFactory) -> UUID:
    async with sessions() as session, session.begin(), across_businesses(session):
        only = await only_business(session)
    if only is None:
        raise Refused("Say which business with --business-id.")
    return only


async def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.evaluation")
    parser.add_argument("--directory", type=Path, default=REPO_ROOT / "eval")
    parser.add_argument("--business-id", type=UUID, help="needed when there are several")
    arguments = parser.parse_args()
    engine = create_engine(load_settings().database_url.get_secret_value())
    try:
        sessions = create_session_factory(engine)
        with acting_for(arguments.business_id or await _only_business(sessions)):
            print(f"Written: {await evaluate(sessions, arguments.directory)}")
    except Refused as refusal:
        raise SystemExit(f"No report was made. {refusal}") from None
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
