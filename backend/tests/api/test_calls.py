import asyncio
import stat
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, update
from sqlalchemy.orm import Session as DbSession

from app.calls.jobs import EMBED, EXTRACT, FIND_NAME, FIND_OPT_OUT, call_jobs
from app.calls.models import Call, CallSource, CallState
from app.core.deps import SessionFactory
from app.core.ids import new_id
from app.jobs.models import Job
from app.jobs.runner import JobKind, run_next
from app.playbooks.models import Playbook, PlaybookVersion
from app.sarvam.agents import VoiceAgents
from app.sarvam.speech import SpeechToText
from tests.api.conftest import Headers
from tests.db.world import NOW, new_call, save, user
from tests.fake_sarvam import ACCOUNT, INTERACTION, FakeSarvam, stereo, word

CALLS = "/api/v1/calls"
Json = dict[str, Any]


class Desk:
    """A finished browser call, and a worker for its jobs."""

    def __init__(
        self, engine: Engine, sessions: SessionFactory, sarvam: FakeSarvam, spec: Json, data: Path
    ) -> None:
        self.engine, self.sessions, self.sarvam, self.data = engine, sessions, sarvam, data
        with DbSession(engine) as db, db.begin():
            playbook = save(db, Playbook(key="visit", name="Visit"))
            version = save(db, PlaybookVersion(playbook_id=playbook.id, version=1, spec=spec))
            self.call = save(
                db,
                new_call(
                    version.id,
                    playbook_spec=spec,
                    source=CallSource.BROWSER,
                    tester_id=save(db, user()).id,
                    state=CallState.PROCESSING,
                    interaction_id=INTERACTION,
                    ended_at=NOW,
                    cost_paise=450,
                ),
            ).id
            save(db, Job(kind="fetch_recording", subject_id=self.call))

    @property
    def recording(self) -> Path:
        return self.data / "recordings" / f"{self.call}.wav"

    def work(self) -> None:
        agents = VoiceAgents(ACCOUNT, self.sarvam.transport)
        speech = SpeechToText(ACCOUNT, "saaras:v4", self.sarvam.transport)

        async def not_this_test(_: UUID) -> None:
            """What happens after the transcript is tested in `test_evidence`."""

        kinds = {
            **call_jobs(self.sessions, agents, speech, self.data),
            FIND_NAME: JobKind(not_this_test, attempts=1),
            FIND_OPT_OUT: JobKind(not_this_test, attempts=1),
            EXTRACT: JobKind(not_this_test, attempts=1),
            EMBED: JobKind(not_this_test, attempts=1),
        }

        async def run_all() -> None:
            while await run_next(self.sessions, kinds):
                pass

        asyncio.run(run_all())

    def make_due(self) -> None:
        with self.engine.begin() as connection:
            connection.execute(update(Job).values(run_after=func.now()))

    def saved(self) -> Call:
        with DbSession(self.engine, expire_on_commit=False) as db:
            return db.get_one(Call, self.call)


@pytest.fixture
def desk(
    sync_engine: Engine,
    session_factory: SessionFactory,
    sarvam: FakeSarvam,
    spec: Json,
    tmp_path: Path,
) -> Desk:
    sarvam.words = {
        "contact.wav": [word("दस", 0.2, 0.4), word("पैकेट", 0.5, 0.6), word("हाँ", 1.5, 1.6)],
        "agent.wav": [word("कितने?", 0, 0.3)],
    }
    sarvam.recording = stereo(2000)
    return Desk(sync_engine, session_factory, sarvam, spec, tmp_path)


def test_a_finished_call_gets_its_recording_and_transcript(
    api: TestClient, manager: Headers, desk: Desk, spec: Json
) -> None:
    desk.work()
    response = api.get(f"{CALLS}/{desk.call}", headers=manager)
    assert response.status_code == 200
    call = response.json()
    assert (call["state"], call["recording_ms"], call["failed_job"]) == ("completed", 2000, None)
    assert (call["playbook"], call["playbook_version"]) == (spec["name"], 1)
    assert [
        (line["speaker"], line["text"], line["start_ms"], line["end_ms"])
        for line in call["transcript"]
    ] == [
        ("agent", "कितने?", 0, 300),
        ("contact", "दस पैकेट", 200, 600),
        ("contact", "हाँ", 1500, 1600),
    ]
    # Neither Sarvam's ID nor anything secret is in what staff see.
    assert not {"interaction_id", "nonce_hash", "tester_id"} & set(call)
    assert INTERACTION not in response.text
    assert stat.S_IMODE(desk.recording.stat().st_mode) == 0o600
    assert [path.name for path in desk.recording.parent.iterdir()] == [desk.recording.name]


def test_running_the_jobs_again_pays_and_adds_nothing(desk: Desk) -> None:
    desk.work()
    paid = desk.sarvam.count("/speech-to-text")
    with desk.engine.begin() as connection:
        connection.execute(update(Job).values(status="queued", attempts=0))
    desk.work()
    assert desk.sarvam.count("/speech-to-text") == paid
    assert desk.saved().state is CallState.COMPLETED


def test_a_second_attempt_replaces_the_transcript(
    api: TestClient, owner: Headers, desk: Desk
) -> None:
    desk.work()
    desk.sarvam.words = {"contact.wav": [word("बीस", 0, 0.2)]}
    with desk.engine.begin() as connection:
        connection.execute(update(Call).values(state=CallState.PROCESSING))
        connection.execute(update(Job).values(status="queued", attempts=0))
    desk.work()
    transcript = api.get(f"{CALLS}/{desk.call}", headers=owner).json()["transcript"]
    assert [line["text"] for line in transcript] == ["बीस"]


@pytest.mark.parametrize(
    ("errors", "too_early"),
    [({"/recordings/": 404}, b""), ({}, b""), ({}, stereo()[:-100])],
    ids=["not found", "empty", "cut"],
)
def test_a_late_recording_is_waited_for(
    desk: Desk, errors: dict[str, int], too_early: bytes
) -> None:
    ready = desk.sarvam.recording
    desk.sarvam.errors, desk.sarvam.recording = errors, too_early
    for _ in range(5):
        desk.work()
        assert desk.saved().recording_ms is None
        desk.make_due()
    desk.sarvam.errors, desk.sarvam.recording = {}, ready
    desk.work()
    assert desk.saved().state is CallState.COMPLETED


@pytest.mark.parametrize(
    ("recording", "error"),
    [
        (stereo(channels=1), "recording_not_stereo_16_bit"),
        (b"<html>Sign in</html>", "recording_not_wav"),
        (bytes(50_000_001), "recording_too_large"),
    ],
    ids=["mono", "not WAV", "too large"],
)
def test_an_unusable_recording_is_never_kept(
    api: TestClient, owner: Headers, desk: Desk, recording: bytes, error: str
) -> None:
    desk.sarvam.recording = recording
    for _ in range(6):
        desk.work()
        desk.make_due()
    call = api.get(f"{CALLS}/{desk.call}", headers=owner).json()
    assert call["failed_job"] == {"kind": "fetch_recording", "error": error}
    assert (call["state"], call["recording_ms"], call["transcript"]) == ("processing", None, [])
    assert list(desk.recording.parent.iterdir()) == []
    assert api.get(f"{CALLS}/{desk.call}/recording", headers=owner).status_code == 404


def test_without_credits_the_transcript_waits_and_the_page_says_so(
    api: TestClient, owner: Headers, desk: Desk
) -> None:
    def shown() -> tuple[str, Json | None, str | None]:
        call = api.get(f"{CALLS}/{desk.call}", headers=owner).json()
        return call["state"], call["failed_job"], call["paused_by"]

    desk.sarvam.errors = {"/speech-to-text": 402}
    for _ in range(6):
        desk.work()
        assert shown() == ("processing", None, "no_credits")
        desk.make_due()
    desk.sarvam.errors = {}
    desk.work()
    assert shown() == ("completed", None, None)


def test_only_the_owner_plays_a_recording(
    api: TestClient, owner: Headers, manager: Headers, desk: Desk
) -> None:
    path = f"{CALLS}/{desk.call}/recording"
    assert api.get(path, headers=owner).status_code == 404
    desk.work()
    played = api.get(path, headers=owner)
    assert played.status_code == 200
    assert played.content == desk.sarvam.recording
    assert (played.headers["cache-control"], played.headers["content-type"]) == (
        "no-store",
        "audio/wav",
    )
    assert api.get(path, headers=manager).status_code == 403
    assert api.get(path).status_code == 401
    assert api.get(f"{CALLS}/{new_id()}/recording", headers=owner).status_code == 404


def test_calls_are_listed_by_state_and_page(
    api: TestClient, manager: Headers, desk: Desk, sync_engine: Engine
) -> None:
    with DbSession(sync_engine) as db, db.begin():
        first = db.get_one(Call, desk.call)
        for _ in range(2):
            save(db, new_call(first.playbook_version_id, playbook_spec=first.playbook_spec))
    listed = api.get(CALLS, headers=manager).json()["items"]
    assert len(listed) == 3
    assert UUID(listed[-1]["id"]) == desk.call
    query = {"state": "completed", "limit": "1"}
    page = api.get(CALLS, params=query, headers=manager).json()
    assert [call["state"] for call in page["items"]] == ["completed"]
    rest = api.get(CALLS, params=query | {"before": page["next_before"]}, headers=manager).json()
    assert (len(rest["items"]), rest["next_before"]) == (1, None)
    assert api.get(CALLS, params={"state": "ringing"}, headers=manager).status_code == 422
