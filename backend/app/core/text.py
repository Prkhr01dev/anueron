import unicodedata
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

# Hindi spelling needs these two; every other invisible character can only hide something.
JOINERS = "\u200c\u200d"


def _reject_hidden(text: str) -> str:
    if any(unicodedata.category(char)[0] in "CZ" and char not in f" {JOINERS}" for char in text):
        raise ValueError("must be a single line without hidden characters")
    return text


OneLine = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
    AfterValidator(_reject_hidden),
]


def comparable(text: str) -> str:
    """Ignores case, spacing and punctuation. Hindi vowel signs are marks, so they are kept."""
    plain = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(
        "".join(" " if unicodedata.category(char)[0] in "PZ" else char for char in plain).split()
    )
