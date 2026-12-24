import re
import unicodedata
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

from app.core.text import JOINERS, OneLine

_FORBIDDEN = (
    (re.compile(r"[{}<>`\\]|\$\("), "must not contain code or template characters"),
    (
        re.compile(r"://|\w\.[^\W\d_]{2,}|\b(?:\d{1,3}\.){3}\d|\blocalhost\b", re.IGNORECASE),
        "must not contain a web address; put a space after a full stop",
    ),
    (
        re.compile(
            r"[\w+/=-]{24,}|\b(?:sk|pk)_\w|\bEAA\w{5}"
            r"|\b(?:password|secret|token|api[ _-]?key)\s*(?:[:=]|is\b|\S*\d)"
            r"|\bbearer\s+\S",
            re.IGNORECASE | re.ASCII,
        ),
        "must not contain a password or key",
    ),
)


def _reject_unsafe(text: str) -> str:
    # Full-width and other look-alike characters are checked as the plain ones they imitate.
    plain = unicodedata.normalize("NFKC", text)
    for joiner in JOINERS:
        plain = plain.replace(joiner, "")
    for pattern, reason in _FORBIDDEN:
        if pattern.search(plain):
            raise ValueError(reason)
    return text


# Playbook text is read out and given to a model as plain words, never followed or executed.
PlainText = Annotated[OneLine, StringConstraints(max_length=500), AfterValidator(_reject_unsafe)]
