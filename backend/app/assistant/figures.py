"""Keeps a model from stating a figure, a name or a finished action (AGENTS rule 5).

It writes `{{r1.completed}}`, and code puts the value there. What it wrote itself may hold no
number, in digits or in words, and may not say that something was done.
"""

import re
import unicodedata
from collections.abc import Collection, Mapping
from dataclasses import dataclass

from app.assistant.phones import TOKEN
from app.evidence.numbers import numbers_in

MAX_REPLY = 1200
_PLACEHOLDER = re.compile(r"\{\{ ?([a-z0-9_.]{1,60}) ?\}\}")
_DONE = re.compile(
    r"\b(?:i|we)(?:['’]ve| have| had)? (?:(?:just|now|already) )?(?:approved|declined|published"
    r"|launched|started|called|sent|saved|imported|uploaded|added|created|stopped|invited|deleted"
    r"|cancelled|changed|updated|scheduled|booked|placed)\b"
    r"|\b(?:has|have) been (?:approved|declined|published|launched|sent|saved|imported|stopped"
    r"|invited|scheduled)\b"
    r"|\b(?:kar|bhej|laga|bula|hata|rok|bana) ?(?:diya|di|diye|chuka|chuki)\b"
    r"|(?:कर|भेज|लगा|बुला|हटा|रोक|बना) ?(?:दिया|दी|दिए|चुका|चुकी)(?![\u0900-\u097f])",
    re.IGNORECASE,
)
_WEB_ADDRESS = re.compile(r"://|\bwww\.", re.IGNORECASE)


@dataclass(frozen=True)
class Fact:
    label: str
    shown: str
    """Written by code, as a person reads it. It may quote a caller, a contact or a file."""
    seen: object
    """What the model gets instead: figures and our own words, never anyone else's text."""


def problems_in(text: str, known: Collection[str] = ()) -> list[str]:
    """Why a model's text cannot be shown. `known` holds the placeholders it may use."""
    unknown = [name for name in _PLACEHOLDER.findall(text) if name not in known]
    own = TOKEN.sub(" ", _PLACEHOLDER.sub(" ", text))
    checks = {
        "The reply is empty.": not text.strip(),
        "The reply is too long.": len(text) > MAX_REPLY,
        "It uses a placeholder that does not exist.": bool(unknown),
        "It contains { or } outside a placeholder.": "{" in own or "}" in own,
        "It states a number. Use a placeholder, or leave the number out.": _states_number(own),
        "It says that something was done. You can only prepare things.": bool(_DONE.search(own)),
        "It contains a web address.": bool(_WEB_ADDRESS.search(own)),
        "It contains hidden characters.": _has_hidden(own),
    }
    return [problem for problem, found in checks.items() if found]


def cites(text: str) -> set[str]:
    return set(_PLACEHOLDER.findall(text))


def fill(text: str, facts: Mapping[str, Fact]) -> str:
    """In one pass, so a value that looks like a placeholder stays as it is."""
    return _PLACEHOLDER.sub(lambda found: facts[found[1]].shown, text)


def outline(text: str) -> str:
    return _PLACEHOLDER.sub("…", text)


def _states_number(text: str) -> bool:
    if any(unicodedata.category(char).startswith("N") for char in text):
        return True
    # "One" and "एक" are also articles, so they alone are allowed.
    return bool(numbers_in(text) - {1.0})


def _has_hidden(text: str) -> bool:
    return any(
        unicodedata.category(char).startswith("C") and char not in "\n\u200c\u200d" for char in text
    )
