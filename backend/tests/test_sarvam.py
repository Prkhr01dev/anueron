import asyncio
import io
from collections.abc import Coroutine
from pathlib import Path
from threading import Thread

import httpx
import pytest
from websockets.exceptions import InvalidStatus
from websockets.http11 import Request, Response
from websockets.sync.server import ServerConnection, serve

from app.core.external import ExternalFailure, OutOfCredits, TryAgainLater
from app.core.ids import new_id
from app.core.language import Language
from app.sarvam import agents
from app.sarvam.agents import VoiceAgents
from app.sarvam.speech import SpeechToText, Word
from tests.fake_sarvam import ACCOUNT, INTERACTION, FakeSarvam, stereo, word

MODEL = "saaras:v4"


def failure_of(work: Coroutine[None, None, object]) -> ExternalFailure:
    with pytest.raises(ExternalFailure) as failed:
        asyncio.run(work)
    return failed.value


async def open_call(sarvam: FakeSarvam) -> None:
    async with VoiceAgents(ACCOUNT, sarvam.transport, sarvam.connect).call(new_id()):
        pass


@pytest.mark.parametrize(
    "url",
    [
        "ws://apps.sarvam.ai/live",
        "https://apps.sarvam.ai/live",
        "wss://evil.test/live",
        "wss://sarvam.ai.evil.test/live",
        "wss://evilsarvam.ai/live",
        "wss://apps.sarvam.ai@evil.test/live",
        "wss://evil.test\\.sarvam.ai/live",
        "wss://evil.test#.sarvam.ai",
        "wss://apps.sarvam.ai:8443/live",
        "",
    ],
)
def test_calls_go_only_to_sarvam(sarvam: FakeSarvam, url: str) -> None:
    sarvam.signed_url = url
    assert failure_of(open_call(sarvam)).code == "sarvam_untrusted_url"
    assert sarvam.connected_to == []


@pytest.mark.parametrize("url", ["wss://sarvam.ai/live", "wss://eu.media.sarvam.ai:443/x?a=1"])
def test_sarvams_own_hosts_are_accepted(sarvam: FakeSarvam, url: str) -> None:
    sarvam.signed_url = url
    asyncio.run(open_call(sarvam))
    assert sarvam.connected_to[0].startswith(url)


def test_a_redirect_cannot_lead_past_the_host_check() -> None:
    def redirect(connection: ServerConnection, _: Request) -> Response:
        response = connection.respond(302, "")
        response.headers["Location"] = "ws://127.0.0.1:1/elsewhere"
        return response

    with serve(lambda _: None, "127.0.0.1", 0, process_request=redirect) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        port = server.socket.getsockname()[1]
        with pytest.raises(InvalidStatus):
            asyncio.run(agents._connect(f"ws://127.0.0.1:{port}"))
        server.shutdown()


@pytest.mark.parametrize(
    ("status", "kind"),
    [
        (402, OutOfCredits),
        (429, TryAgainLater),
        (500, TryAgainLater),
        (502, TryAgainLater),
        (503, TryAgainLater),
        (302, ExternalFailure),
        (400, ExternalFailure),
        (401, ExternalFailure),
        (403, ExternalFailure),
        (408, ExternalFailure),
        (504, ExternalFailure),
    ],
)
def test_only_some_failures_are_worth_retrying(
    sarvam: FakeSarvam, tmp_path: Path, status: int, kind: type[ExternalFailure]
) -> None:
    recordings = _recordings(tmp_path)
    for part in ("/recordings/", "/speech-to-text", "contact.wav"):
        sarvam.errors = {part: status}
        before = sarvam.count(part)
        if part == "/recordings/":
            client = VoiceAgents(ACCOUNT, sarvam.transport)
            failure = failure_of(client.download_recording(INTERACTION, io.BytesIO()))
        else:
            speech = SpeechToText(ACCOUNT, MODEL, sarvam.transport)
            failure = failure_of(transcribe(speech, recordings, None))
        assert (type(failure), failure.code) == (kind, f"sarvam_{status}")
        # The SDK would try again by itself, twice, if it saw the error.
        assert sarvam.count(part) == before + 1


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (httpx.ReadTimeout("signed-sentinel"), "sarvam_timeout"),
        (httpx.ConnectError("signed-sentinel"), "sarvam_unreachable"),
    ],
)
def test_a_network_failure_is_retried_and_quotes_nothing(error: Exception, code: str) -> None:
    def fail(_: httpx.Request) -> httpx.Response:
        raise error

    client = VoiceAgents(ACCOUNT, httpx.MockTransport(fail))
    failure = failure_of(client.download_recording(INTERACTION, io.BytesIO()))
    assert isinstance(failure, TryAgainLater)
    assert (str(failure), failure.__suppress_context__) == (code, True)


def test_sarvam_can_ask_for_a_longer_wait() -> None:
    def busy(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "90"})

    client = VoiceAgents(ACCOUNT, httpx.MockTransport(busy))
    failure = failure_of(client.download_recording(INTERACTION, io.BytesIO()))
    assert isinstance(failure, TryAgainLater)
    assert failure.retry_after == 90


def test_a_recording_over_the_limit_is_not_kept_reading(
    sarvam: FakeSarvam, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(agents, "MAX_RECORDING_BYTES", 1000)
    client, file = VoiceAgents(ACCOUNT, sarvam.transport), io.BytesIO()
    failure = failure_of(client.download_recording(INTERACTION, file))
    assert (failure.code, len(file.getvalue())) == ("recording_too_large", 0)


async def transcribe(
    speech: SpeechToText,
    recordings: list[Path],
    language: Language | None = None,
    batch_id: str | None = None,
    saved: list[str] | None = None,
) -> list[list[Word]]:
    async def save(batch: str) -> None:
        if saved is not None:
            saved.append(batch)

    return await speech.transcribe(recordings, language, batch_id=batch_id, save_batch=save)


def _recordings(folder: Path) -> list[Path]:
    paths = [folder / "contact.wav", folder / "agent.wav"]
    for path in paths:
        path.write_bytes(stereo(channels=1))
    return paths


def test_both_speakers_are_transcribed_in_one_job(sarvam: FakeSarvam, tmp_path: Path) -> None:
    sarvam.words = {
        "contact.wav": [word("दस", 0.1, 0.4), word("पैकेट", None, None)],
        "agent.wav": [],
    }
    speech = SpeechToText(ACCOUNT, MODEL, sarvam.transport)
    contact, agent = asyncio.run(transcribe(speech, _recordings(tmp_path), Language.HINDI))
    assert [(each.text, each.start, each.end) for each in contact] == [
        ("दस", 0.1, 0.4),
        ("पैकेट", None, None),
    ]
    assert agent == []
    created = sarvam.requests[0]
    for expected in (MODEL, '"timestamp_granularity":"word"', "hi-IN", '"transcribe"'):
        assert expected in created.content.decode().replace(": ", ":")
    assert sarvam.count("/speech-to-text/job/v1") > 0
    assert sorted(path.name for path in tmp_path.iterdir()) == ["agent.wav", "contact.wav"]


def test_a_failed_batch_is_not_retried(sarvam: FakeSarvam, tmp_path: Path) -> None:
    sarvam.job_state = "Failed"
    speech = SpeechToText(ACCOUNT, MODEL, sarvam.transport)
    failure = failure_of(transcribe(speech, _recordings(tmp_path), None))
    assert (type(failure), failure.code) == (ExternalFailure, "transcription_failed")


def test_a_plain_http_upload_link_is_refused(sarvam: FakeSarvam, tmp_path: Path) -> None:
    sarvam.storage = "http://storage.example"
    speech = SpeechToText(ACCOUNT, MODEL, sarvam.transport)
    failure = failure_of(transcribe(speech, _recordings(tmp_path), None))
    assert failure.code == "sarvam_insecure_url"
    assert sarvam.count("contact.wav") == 0


def test_a_retry_resumes_the_batch_already_paid_for(sarvam: FakeSarvam, tmp_path: Path) -> None:
    speech, recordings = SpeechToText(ACCOUNT, MODEL, sarvam.transport), _recordings(tmp_path)
    saved: list[str] = []
    sarvam.errors = {"/download-files": 503}
    failure = failure_of(transcribe(speech, recordings, saved=saved))
    assert (type(failure), saved) == (TryAgainLater, ["job"])
    sarvam.errors, before = {}, len(sarvam.requests)
    asyncio.run(transcribe(speech, recordings, batch_id="job", saved=saved))
    later = [(each.method, each.url.path) for each in sarvam.requests[before:]]
    assert saved == ["job"]
    assert not [path for method, path in later if method == "PUT" or path.endswith("/start")]


@pytest.mark.parametrize("name", ["/outside/contact.wav", "../contact.wav", "other.wav"])
def test_sarvam_cannot_choose_where_a_file_is_written(
    sarvam: FakeSarvam, tmp_path: Path, name: str
) -> None:
    sarvam.output_names = (name, "agent.wav")
    speech = SpeechToText(ACCOUNT, MODEL, sarvam.transport)
    failure = failure_of(transcribe(speech, _recordings(tmp_path)))
    assert failure.code == "transcription_incomplete"
    assert sarvam.count("/download-files") == 0


def test_an_impossible_time_or_character_does_not_lose_the_transcript() -> None:
    said = '{"text": "a\\u0000b", "start": NaN, "end": -1}'
    word = Word.model_validate_json(said)
    assert (word.text, word.start, word.end) == ("ab", None, None)
