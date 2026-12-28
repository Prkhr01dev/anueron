from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls import repository
from app.calls.recording import recording_path
from app.calls.schemas import CallDetail, CallFilter, CallProposal, FailedJob, TranscriptLine
from app.calls.spending import paused_calls
from app.core.errors import found
from app.core.paging import AnyRow, Slice
from app.evidence.repository import captured_values
from app.jobs.queue import failed_job
from app.opt_outs.service import opt_out_of


async def list_calls(session: AsyncSession, query: CallFilter) -> Slice[AnyRow]:
    return await repository.calls(session, query)


async def get_call(session: AsyncSession, call_id: UUID) -> CallDetail:
    call = found(await repository.call(session, call_id), "Call")
    job = await failed_job(session, call_id)
    return CallDetail(
        id=call.id,
        contact_id=call.contact_id,
        contact_name=await repository.contact_name(session, call),
        playbook=str(call.playbook_spec["name"]),
        playbook_version=await repository.playbook_version(session, call),
        direction=call.direction,
        source=call.source,
        state=call.state,
        cost_paise=call.cost_paise,
        recording_ms=call.recording_ms,
        manager_answered=call.manager_answered,
        started_at=call.started_at,
        ended_at=call.ended_at,
        created_at=call.created_at,
        transcript=[
            TranscriptLine.model_validate(line, from_attributes=True)
            for line in await repository.transcript(session, call_id)
        ],
        values=await captured_values(session, call_id),
        proposals=[
            CallProposal.model_validate(item, from_attributes=True)
            for item in await repository.proposals(session, call_id)
        ],
        failed_job=FailedJob(kind=job.kind, error=job.error) if job and job.error else None,
        paused_by=(await paused_calls(session, [call_id])).get(call_id),
        opt_out=await opt_out_of(session, call),
    )


async def saved_recording(session: AsyncSession, data_dir: Path, call_id: UUID) -> Path:
    call = found(await repository.call(session, call_id), "Recording")
    found(call.recording_ms, "Recording")
    path = recording_path(data_dir, call_id)
    return found(path if path.is_file() else None, "Recording")
