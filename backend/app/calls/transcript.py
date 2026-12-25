"""Turns two lists of timed words into one conversation."""

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass

from app.calls.models import Speaker
from app.sarvam.speech import Word

PAUSE_MS = 700


@dataclass(frozen=True)
class Spoken:
    speaker: Speaker
    text: str
    start_ms: int
    end_ms: int


def conversation(words: Mapping[Speaker, Sequence[Word]], duration_ms: int) -> list[Spoken]:
    """In the order people began to speak, so overlapping speech stays with its speaker."""
    spoken = [
        Spoken(speaker, *utterance)
        for speaker, said in words.items()
        for utterance in _utterances(said, duration_ms)
    ]
    return sorted(spoken, key=lambda each: (each.start_ms, each.end_ms))


def _utterances(words: Sequence[Word], duration_ms: int) -> Iterator[tuple[str, int, int]]:
    """Splits at pauses. A word without a time stays beside its neighbour, so no speech is lost."""
    text: list[str] = []
    span: tuple[int, int] | None = None
    for word in words:
        if word.start is not None and word.end is not None:
            start, end = (min(round(at * 1000), duration_ms) for at in (word.start, word.end))
            if span and start - span[1] > PAUSE_MS:
                yield " ".join(text), *span
                text, span = [], None
            span = (span[0], max(span[1], end)) if span else (start, max(start, end))
        text.append(word.text)
    if text:
        # With no times at all, the whole recording is the only honest range.
        yield " ".join(text), *(span or (0, duration_ms))
