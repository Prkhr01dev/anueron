"""Cutting the few seconds that prove a value out of a recording (SECURITY D5)."""

import io
import wave
from collections.abc import Sequence
from pathlib import Path

from app.core.text import comparable
from app.evidence.repository import Passage

_MARGIN_MS = 500
_LONGEST_MS = 12_000
MAX_CLIP_MS = 30_000


def clip_ranges(passages: Sequence[Passage], recording_ms: int) -> list[tuple[int, int]]:
    """Where to cut, in order and without overlaps. Empty if that would be most of the call."""
    ranges: list[tuple[int, int]] = []
    for passage in sorted(passages, key=lambda each: each.start_ms):
        start, end = _around_quote(passage)
        start, end = max(0, start - _MARGIN_MS), min(recording_ms, end + _MARGIN_MS)
        if ranges and start <= ranges[-1][1]:
            ranges[-1] = (ranges[-1][0], max(end, ranges[-1][1]))
        else:
            ranges.append((start, end))
    # The last words hold the final answer, so they are the ones to keep.
    while (extra := sum(end - start for start, end in ranges) - MAX_CLIP_MS) > 0:
        start, end = ranges.pop(0)
        if end - start > extra:
            ranges.insert(0, (start + extra, end))
    return [] if sum(end - start for start, end in ranges) >= recording_ms else ranges


def _around_quote(passage: Passage) -> tuple[int, int]:
    """Someone may speak for a minute without a pause. Then only the part near the quote."""
    length = passage.end_ms - passage.start_ms
    if length <= _LONGEST_MS:
        return passage.start_ms, passage.end_ms
    text = comparable(passage.text)
    quote = comparable(passage.quote.split("\n")[-1])
    middle = max(0, text.find(quote)) + len(quote) / 2
    # Words have no times of their own any more, so assume an even pace.
    centre = passage.start_ms + round(length * middle / max(1, len(text)))
    start = min(max(passage.start_ms, centre - _LONGEST_MS // 2), passage.end_ms - _LONGEST_MS)
    return start, start + _LONGEST_MS


def cut(recording: Path, ranges: Sequence[tuple[int, int]]) -> bytes:
    clip = io.BytesIO()
    with wave.open(str(recording)) as audio, wave.open(clip, "wb") as out:
        out.setparams(audio.getparams())
        rate = audio.getframerate()
        for start, end in ranges:
            audio.setpos(min(start * rate // 1000, audio.getnframes()))
            out.writeframes(audio.readframes((end - start) * rate // 1000))
    return clip.getvalue()
