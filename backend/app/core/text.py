import unicodedata
from collections.abc import Callable
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

# Hindi spelling needs these two; every other invisible character can only hide something.
JOINERS = "\u200c\u200d"
_NUKTA = "\u093c"


def _reject_hidden(text: str) -> str:
    if any(unicodedata.category(char)[0] in "CZ" and char not in f" {JOINERS}" for char in text):
        raise ValueError("must be a single line without hidden characters")
    return text


OneLine = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
    AfterValidator(_reject_hidden),
]


def tidy(text: str) -> str:
    """One line without hidden characters, for a name that a model wrote. Nothing is refused."""
    return " ".join(
        "".join(
            char
            for char in " ".join(text.split())
            if char in JOINERS or unicodedata.category(char)[0] != "C"
        ).split()
    )


def comparable(text: str) -> str:
    """Ignores case, spacing and punctuation. Hindi vowel signs are marks, so they are kept.

    The dot below a letter goes: people and speech recognition write "सर्फ़" and "सर्फ" alike.
    """
    plain = unicodedata.normalize("NFKC", text).casefold().replace(_NUKTA, "")
    return " ".join(
        "".join(" " if unicodedata.category(char)[0] in "PZ" else char for char in plain).split()
    )


def change_text(value: object, change: Callable[[str], str]) -> object:
    """JSON data with every text in it changed, and everything else as it was."""
    if isinstance(value, str):
        return change(value)
    if isinstance(value, dict):
        return {key: change_text(each, change) for key, each in value.items()}
    if isinstance(value, list):
        return [change_text(each, change) for each in value]
    return value
