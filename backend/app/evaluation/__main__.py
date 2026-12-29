"""`make eval`: measures saved calls against their persona cards (FR-15, PRD 10)."""

import argparse
import asyncio
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPO_ROOT, load_settings
from app.core.db import create_engine, create_session_factory
from app.core.deps import SessionFactory
from app.core.tenancy import across_businesses, acting_for
from app.evaluation import consultant, saved
from app.evaluation.inputs import REPORT, RESULTS, Inputs, Refused, read_inputs
from app.evaluation.report import Compared, combine, summarise, write, write_without_calls
from app.evaluation.score import score
from app.identity.repository import only_business


def report_without_calls(folder: Path, inputs: Inputs) -> Path:
    """Before the first call. No `report.json`, because no call was measured."""
    report = folder / REPORT
    report.write_text(write_without_calls(combine(None, consultant.all_rounds(folder)), inputs))
    return report


async def evaluate(sessions: SessionFactory, folder: Path, inputs: Inputs) -> Path:
    """For the business in force. Replaces the results only when everything could be measured."""
    async with sessions() as session, session.begin():
        read_only = {"isolation_level": "REPEATABLE READ", "postgresql_readonly": True}
        await session.connection(execution_options=read_only)
        calls = summarise(await _compare(session, inputs))
    report = folder / REPORT
    text = write(combine(calls, consultant.all_rounds(folder)))
    # The app shows this file, so its page and the report cannot differ.
    (folder / RESULTS).write_text(calls.model_dump_json(indent=2) + "\n")
    report.write_text(text)
    return report


async def _compare(session: AsyncSession, inputs: Inputs) -> Compared:
    scores = {}
    for name, persona in inputs.personas.items():
        call_id = inputs.calls.get(name)
        call = await saved.saved_call(session, name, call_id) if call_id else None
        scores[name] = score(name, persona, call)
    return Compared(
        inputs=inputs,
        scores=scores,
        playbooks={name: persona.playbook for name, persona in inputs.personas.items()},
        unapproved_changes=await saved.unapproved_changes(session),
        versions=await saved.versions(session, inputs.calls.values()),
    )


async def _only_business(sessions: SessionFactory) -> UUID:
    async with sessions() as session, session.begin(), across_businesses(session):
        only = await only_business(session)
    if only is None:
        raise Refused("Say which business with --business-id.")
    return only


async def _measure(folder: Path, inputs: Inputs, business_id: UUID | None) -> Path:
    engine = create_engine(load_settings().database_url.get_secret_value())
    try:
        sessions = create_session_factory(engine)
        with acting_for(business_id or await _only_business(sessions)):
            return await evaluate(sessions, folder, inputs)
    finally:
        await engine.dispose()


async def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.evaluation")
    parser.add_argument("--directory", type=Path, default=REPO_ROOT / "eval")
    parser.add_argument("--business-id", type=UUID, help="needed when there are several")
    arguments = parser.parse_args()
    folder = arguments.directory
    try:
        inputs = read_inputs(folder)
        if inputs.calls:
            print(f"Written: {await _measure(folder, inputs, arguments.business_id)}")
        else:
            print(f"Written, without any test call: {report_without_calls(folder, inputs)}")
    except Refused as refusal:
        raise SystemExit(f"No report was made. {refusal}") from None


if __name__ == "__main__":
    asyncio.run(main())
