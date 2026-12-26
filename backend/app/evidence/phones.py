"""Hiding phone numbers that were read out in a call (SECURITY M6).

When a list of numbers could also be a phone number, it is hidden: a person can listen to the
call, but a number that was shown cannot be taken back.
"""

import re
import unicodedata
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from app.evidence.numbers import ENGLISH_TENS, MARKS, UNIT_WORDS, plain_word, word_set

HIDDEN = "[number removed]"

# An amount such as 1,00,000 is one token, so its zeros are not read as part of a phone number.
_AMOUNT = r"(?<![\d,])[1-9]\d{0,2}(?:,\d{2,3})*,000(?!,?\d)"
_PIECE = re.compile(rf"(?P<amount>{_AMOUNT})|(?P<digits>\d+)|(?:[^\W\d_]|[{MARKS}])+|\S|\n")
_SHORTEST = 9
_LONGEST = 16
_REPEATS = {"double": 2, "डबल": 2, "triple": 3, "ट्रिपल": 3}
_ZERO = word_set("o oh ओ ओह")
_FILLERS = word_set("और फिर and then aur phir")
_MOBILE = re.compile(r"(?:0|0?0?91)?[6-9]\d{9}")


@dataclass(frozen=True)
class _Group:
    """Digits said together, and where."""

    digits: str
    start: int
    end: int
    apart: bool
    """After a comma, a full stop or a new line, as the items of a list are too."""


def without_phone_numbers(text: str) -> str:
    return mask_lines([text])[0]


def phone_spans(text: str) -> list[tuple[int, int]]:
    """Where each phone number starts and ends, with any digits said just before it."""
    return [(run[0].start, run[-1].end) for run in _runs(text) if _has_phone_number(run)]


def mask_lines(lines: Sequence[str]) -> list[str]:
    """What one speaker said in a row. A number may begin on one line and end on another."""
    spans = phone_spans("\n".join(lines))
    shown, offset = [], 0
    for line in lines:
        shown.append(_cut(line, [(start - offset, end - offset) for start, end in spans]))
        offset += len(line) + 1
    return shown


def _cut(line: str, spans: Sequence[tuple[int, int]]) -> str:
    parts, at = [], 0
    for start, end in spans:
        if end > 0 and start < len(line):
            parts.append(line[at : max(0, start)])
            at = min(end, len(line))
    return HIDDEN.join([*parts, line[at:]])


def _runs(text: str) -> Iterator[list[_Group]]:
    """Digits and digit words with nothing between them but punctuation and small words."""
    run: list[_Group] = []
    apart, repeat, tens = False, 1, False
    for piece in _PIECE.finditer(text):
        word = plain_word(piece.group())
        digits = None if piece["amount"] else _digits(word, is_number=bool(piece["digits"]))
        if digits:
            start, end = piece.span()
            if tens and len(digits) == 1 and digits != "0" and not apart:
                tens_group = run.pop()
                digits, start, apart = (
                    tens_group.digits[0] + digits,
                    tens_group.start,
                    tens_group.apart,
                )
            each = [digits] * repeat
            run += [_Group(part, start, end, apart and not at) for at, part in enumerate(each)]
            apart, repeat, tens = False, 1, word in ENGLISH_TENS
        elif word in _REPEATS:
            repeat = _REPEATS[word]
        elif word in _FILLERS or _separates(word):
            apart = True
        elif not _is_ignored(word):
            if run:
                yield run
            run, apart, repeat, tens = [], False, 1, False
    if run:
        yield run


def _digits(word: str, *, is_number: bool) -> str | None:
    if is_number:
        return "".join(str(unicodedata.decimal(char)) for char in word)
    if word in _ZERO:
        return "0"
    value = UNIT_WORDS.get(word, 0.5)
    return str(int(value)) if value.is_integer() else None


def _separates(word: str) -> bool:
    """A colon is not here, because it is for times. Nor are signs, which are for prices."""
    return word == "\n" or (
        word not in ("", ":", "(", ")")
        and all(unicodedata.category(char) in ("Pc", "Pe", "Po", "Ps") for char in word)
    )


def _is_ignored(word: str) -> bool:
    """Dashes, brackets and marks without a letter hold one number together."""
    return all(
        char in "+()" or unicodedata.category(char) == "Pd" or unicodedata.category(char)[0] in "MC"
        for char in word
    )


def _has_phone_number(run: Sequence[_Group]) -> bool:
    """In any part of a run, because a quantity may come just before the number."""
    for first in range(len(run)):
        digits, apart = "", False
        for last in range(first, len(run)):
            digits += run[last].digits
            apart |= run[last].apart and last > first
            if len(digits) >= _SHORTEST and _is_phone(run[first : last + 1], digits, apart):
                return True
            if len(digits) > _LONGEST:
                break
    return False


def _is_phone(groups: Sequence[_Group], digits: str, apart: bool) -> bool:
    parts = [group.digits for group in groups]
    if any(len(part) >= _SHORTEST or (len(part) > 1 and part[0] == "0") for part in parts):
        return True
    if all(len(part) == 1 for part in parts):
        return True
    if len(parts) > 2 and all(_is_round(part) for part in parts):
        return False  # "10, 20, 30, 40, 50" are quantities.
    return not apart or bool(_MOBILE.fullmatch(digits))


def _is_round(digits: str) -> bool:
    return int(digits) % (5 if len(digits) <= 2 else 50) == 0
