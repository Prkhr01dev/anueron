"""Sarvam speech to text (`api.sarvam.ai`), through its official SDK."""

from collections.abc import Awaitable, Callable, Sequence
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

import httpx
from pydantic import AfterValidator, BaseModel, ValidationError
from sarvamai import AsyncSarvamAI

from app.core.config import SarvamAccount
from app.core.external import ExternalFailure
from app.core.language import Language
from app.sarvam.http import external_errors, http_client

_WAIT_SECONDS = 600


def _placed(seconds: float) -> float | None:
    """An impossible time counts as no time, so one bad word cannot lose a paid transcript."""
    return seconds if isfinite(seconds) and seconds >= 0 else None


# PostgreSQL cannot store a NUL character.
_Text = Annotated[str, AfterValidator(lambda text: text.replace("\0", ""))]
# From the start. Sarvam sends null for a word it could not place.
_Seconds = Annotated[float, AfterValidator(_placed)] | None


class Word(BaseModel):
    text: _Text
    start: _Seconds = None
    end: _Seconds = None


class _Output(BaseModel):
    transcript: str
    words: list[Word] | None = None


class SpeechToText:
    def __init__(
        self,
        account: SarvamAccount,
        model: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._model = model
        self._http = http_client(transport)
        self._sdk = AsyncSarvamAI(
            api_subscription_key=account.speech_key.get_secret_value(), httpx_client=self._http
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def transcribe(
        self,
        recordings: Sequence[Path],
        language: Language | None,
        *,
        batch_id: str | None,
        save_batch: Callable[[str], Awaitable[None]],
    ) -> list[list[Word]]:
        """The words of each recording, in order. Without a language, Sarvam detects it.

        A batch is paid for when it starts, so its ID is saved first and a retry resumes it.
        """
        with external_errors(), TemporaryDirectory(dir=recordings[0].parent) as outputs:
            jobs = self._sdk.speech_to_text_job
            if batch_id:
                job = await jobs.get_job(batch_id)
                started = (await job.get_status()).job_state.lower() != "accepted"
            else:
                job = await jobs.create_job(
                    model=self._model,
                    mode="transcribe",
                    language_code=language or "unknown",
                    timestamp_granularity="word",
                )
                await save_batch(job.job_id)
                started = False
            if not started:
                await job.upload_files([str(path) for path in recordings])
                await job.start()
            status = await job.wait_until_complete(timeout=_WAIT_SECONDS)
            if status.job_state.lower() != "completed":
                raise ExternalFailure("transcription_failed")
            # The SDK uses these names as paths, so only ours may pass.
            named = {each["input_file"] for each in await job.get_output_mappings()}
            if named != {path.name for path in recordings}:
                raise ExternalFailure("transcription_incomplete")
            await job.download_outputs(outputs)
            return [_words(Path(outputs) / f"{path.name}.json") for path in recordings]


def _words(output: Path) -> list[Word]:
    try:
        result = _Output.model_validate_json(output.read_bytes())
    except (OSError, ValidationError):
        # The batch can complete without one of its files.
        raise ExternalFailure("transcription_incomplete") from None
    if not result.words and result.transcript.strip():
        raise ExternalFailure("transcription_without_times")
    return result.words or []
