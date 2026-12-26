"""Cuts a transcript into questions and replies."""

from collections.abc import Sequence
from itertools import groupby

from app.calls.models import Speaker, Utterance
from app.evidence.phones import mask_lines

# Far below the model's limit even in Hindi. One text that is too long fails the whole request.
_MAX_CHARS = 5000


def exchanges(lines: Sequence[Utterance]) -> list[Sequence[Utterance]]:
    """What the agent said, then the contact's reply. Without a reply there is nothing to find."""
    found: list[Sequence[Utterance]] = []
    asked: list[Utterance] = []
    for speaker, spoken in groupby(lines, key=lambda line: line.speaker):
        if speaker is Speaker.AGENT:
            asked = list(spoken)
        else:
            found.append([*asked, *spoken])
            asked = []
    return found


def searchable(exchange: Sequence[Utterance]) -> str:
    """The text that a model reads: never a phone number (SECURITY M6)."""
    texts: list[str] = []
    for _, spoken in groupby(exchange, key=lambda line: line.speaker):
        texts += mask_lines([line.text for line in spoken])
    # The reply is what people search for, so it is the question that is cut.
    return "\n".join(texts)[-_MAX_CHARS:]
