"""What happens after a call: fetch the recording, then write down who said what."""

import asyncio
from collections.abc import Mapping
from dataclasses import asdict
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from app.calls import repository
from app.calls.ending import FETCH_RECORDING
from app.calls.models import CallState, Speaker, Utterance
from app.calls.recording import duration_of, recording_path, replacing, split_channels
from app.calls.transcript import conversation
from app.core.deps import SessionFactory
from app.core.external import ExternalFailure
from app.jobs.queue import enqueue
from app.jobs.runner import JobKind
from app.playbooks.spec import PlaybookSpec
from app.sarvam.agents import VoiceAgents
from app.sarvam.speech import SpeechToText

TRANSCRIBE = "transcribe"
EXTRACT = "extract"
FIND_OPT_OUT = "find_opt_out"
FIND_NAME = "find_name"
EMBED = "embed"


def call_jobs(
    sessions: SessionFactory, agents: VoiceAgents, speech: SpeechToText, data_dir: Path
) -> Mapping[str, JobKind]:
    return {
        FETCH_RECORDING: JobKind(partial(fetch_recording, sessions, agents, data_dir), attempts=6),
        TRANSCRIBE: JobKind(partial(transcribe, sessions, speech, data_dir), attempts=4, paid=True),
    }


async def fetch_recording(
    sessions: SessionFactory, agents: VoiceAgents, data_dir: Path, call_id: UUID
) -> None:
    async with sessions() as session:
        call = await repository.call(session, call_id)
    if call is None or call.interaction_id is None:
        raise ExternalFailure("no_recording")
    with replacing(recording_path(data_dir, call_id)) as file:
        await agents.download_recording(call.interaction_id, file)
        duration_ms = await asyncio.to_thread(duration_of, file)
    async with sessions() as session, session.begin():
        await repository.update_call(session, call_id, recording_ms=duration_ms)
        await enqueue(session, TRANSCRIBE, call_id)


async def transcribe(
    sessions: SessionFactory, speech: SpeechToText, data_dir: Path, call_id: UUID
) -> None:
    async with sessions() as session:
        call = await repository.call(session, call_id)
    if call is None or call.recording_ms is None:
        raise ExternalFailure("no_recording")
    if call.state is not CallState.PROCESSING:
        return  # An earlier attempt saved the result, and paying twice would change nothing.

    async def save_batch(batch_id: str) -> None:
        async with sessions() as session, session.begin():
            await repository.update_call(session, call_id, transcription_id=batch_id)

    languages = PlaybookSpec.model_validate(call.playbook_spec).languages
    recording = recording_path(data_dir, call_id)
    with TemporaryDirectory(dir=recording.parent) as folder:
        contact, agent = Path(folder) / "contact.wav", Path(folder) / "agent.wav"
        await asyncio.to_thread(split_channels, recording, left=contact, right=agent)
        words = await speech.transcribe(
            [contact, agent],
            languages[0] if len(languages) == 1 else None,
            batch_id=call.transcription_id,
            save_batch=save_batch,
        )
    said = dict(zip((Speaker.CONTACT, Speaker.AGENT), words, strict=True))
    lines = [
        Utterance(call_id=call_id, seq=seq, **asdict(spoken))
        for seq, spoken in enumerate(conversation(said, call.recording_ms))
    ]
    async with sessions() as session, session.begin():
        call = await repository.lock_call(session, call_id)
        if call is None or call.state is not CallState.PROCESSING:
            return  # Deleted meanwhile, which is possible once this job's lease has ended.
        await repository.replace_transcript(session, call_id, lines)
        await repository.update_call(session, call_id, state=CallState.COMPLETED)
        await enqueue(session, FIND_OPT_OUT, call_id)
        await enqueue(session, EXTRACT, call_id)
        await enqueue(session, FIND_NAME, call_id)
        await enqueue(session, EMBED, call_id)
