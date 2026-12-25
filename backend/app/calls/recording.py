"""Recordings on disk (SECURITY I1, I2, D5). Pure apart from reading and writing the given paths."""

import os
import wave
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import IO
from uuid import UUID

from app.core.external import ExternalFailure, TryAgainLater

MAX_RECORDING_MS = 15 * 60 * 1000


def recording_path(data_dir: Path, call_id: UUID) -> Path:
    return data_dir / "recordings" / f"{call_id}.wav"


@contextmanager
def replacing(path: Path) -> Iterator[IO[bytes]]:
    """A private file that takes the place of `path` only if the block succeeds."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # The same name each time, so a crashed attempt leaves nothing that the next one misses.
    part = path.with_suffix(".part")
    part.unlink(missing_ok=True)
    try:
        with open(os.open(part, os.O_RDWR | os.O_CREAT | os.O_EXCL, 0o600), "w+b") as file:
            yield file
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)


def duration_of(recording: IO[bytes]) -> int:
    """In milliseconds. Fails unless this really is a recording we can split by speaker.

    Seconds after a call, Sarvam can answer 200 with a file that is not usable yet.
    """
    recording.seek(0)
    try:
        with wave.open(recording, "rb") as audio:
            shape = (audio.getnchannels(), audio.getsampwidth())
            frames, rate = audio.getnframes(), audio.getframerate()
            size = len(audio.readframes(frames))
    except (wave.Error, EOFError, RuntimeError):
        raise TryAgainLater("recording_not_wav") from None
    if shape != (2, 2):
        raise ExternalFailure("recording_not_stereo_16_bit")
    if not frames or not rate or size != frames * 4:
        raise TryAgainLater("recording_incomplete")
    duration = max(1, frames * 1000 // rate)
    if duration > MAX_RECORDING_MS:
        raise ExternalFailure("recording_too_long")
    return duration


def split_channels(recording: Path, left: Path, right: Path) -> None:
    with wave.open(str(recording)) as audio:
        rate = audio.getframerate()
        samples = memoryview(audio.readframes(audio.getnframes())).cast("h")
    for side, path in enumerate((left, right)):
        with wave.open(str(path), "wb") as mono:
            mono.setnchannels(1)
            mono.setsampwidth(2)
            mono.setframerate(rate)
            mono.writeframes(samples[side::2].tobytes())
