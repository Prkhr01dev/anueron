"""The checks that need no model: is the value really in the words it cites, and allowed?

Each one errs towards a person. A value that passes here still has to pass Prism.
"""

from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from app.calls.models import Speaker, Utterance
from app.core.errors import InvalidInput
from app.core.text import comparable
from app.evidence.dates import date_was_said
from app.evidence.models import ReviewReason
from app.evidence.numbers import numbers_in, word_set, words_of
from app.evidence.schemas import LineItem
from app.playbooks.spec import (
    AddressField,
    ChoiceField,
    DateField,
    LineItemsField,
    NumberField,
    PlaybookField,
    TextField,
)

_YES = word_set(
    "हाँ हां जी हम्म हूँ सही ठीक बिल्कुल बिलकुल yes yeah yep ok okay right correct sure "
    "haan han ha hmm ji sahi theek thik bilkul"
)
_NO = word_set(
    "नहीं नही ना मत कैंसल कैंसिल हटा हटाओ हटाइए हटाना no not nope cancel remove "
    "nahi nahin nahee mat hata hatao"
)
_CHANGE = _NO | word_set(
    "गलत लेकिन मगर बदल बदलो बदलकर बल्कि बजाय रुको रुकिए सॉरी "
    "wrong but change instead actually rather wait sorry galat badal ruko balki"
)
_AS_BEFORE = word_set(
    "वही वहीं पुराना पुराने पुरानी पिछला पिछले पिछली हमेशा same usual previous last before earlier "
    "wahi vahi purana purane pichla pichle hamesha"
)
# These come before the thing they refuse, as in "no shirt" or "without soap".
_NO_BEFORE = word_set("no not cancel remove without बिना")


@dataclass(frozen=True)
class Exchange:
    """A value's evidence, and the call around it."""

    lines: Sequence[Utterance]
    quotes: Mapping[UUID, str]
    cited_anywhere: Collection[UUID]
    """Lines behind any value of this call, so already understood as being about something."""

    @property
    def cited(self) -> list[Utterance]:
        return [line for line in self.lines if line.id in self.quotes]

    @property
    def from_contact(self) -> list[Utterance]:
        return [line for line in self.cited if line.speaker is Speaker.CONTACT]

    @property
    def heard(self) -> str:
        """What the contact said, or agreed to when it was read back. One line per utterance."""
        return "\n".join(
            line.text
            for line in self.cited
            if line.speaker is Speaker.CONTACT or self._was_confirmed(line)
        )

    @property
    def later(self) -> Iterator[Utterance]:
        """The contact's lines from the first cited one on."""
        first = self.from_contact[0].seq
        return (
            line for line in self.lines if line.speaker is Speaker.CONTACT and line.seq >= first
        )

    def _was_confirmed(self, read_back: Utterance) -> bool:
        """Only by a reply that directly follows, with nothing between them but cited lines.

        Short replies are sometimes missing from a transcript, and then a later "yes" may be the
        answer to another question.
        """
        for line in self.lines:
            if line.seq <= read_back.seq:
                continue
            if line.id not in self.quotes:
                return False
            if line.speaker is Speaker.CONTACT:
                words = word_set(line.text)
                only_repeats = numbers_in(line.text) <= numbers_in(read_back.text)
                return bool(words & _YES) and not words & _CHANGE and only_repeats
        return False


def find_problem(
    asked: PlaybookField, value: object, exchange: Exchange, called_on: date
) -> ReviewReason | None:
    if not all(quote_matches(exchange.quotes[line.id], line.text) for line in exchange.cited):
        return ReviewReason.QUOTE_NOT_FOUND
    if not exchange.from_contact:
        return ReviewReason.CONTACT_NOT_HEARD
    if isinstance(asked, AddressField) and not _names_a_place(value):
        return ReviewReason.UNCLEAR
    if not _is_allowed(asked, value, called_on):
        return ReviewReason.NOT_ALLOWED
    if not _was_said(asked, value, exchange.heard, called_on):
        return ReviewReason.NOT_HEARD
    if _changed_later(asked, value, exchange):
        return ReviewReason.CHANGED_LATER
    return None


def quote_matches(quote: str, text: str) -> bool:
    """Whole words only, so a quoted "10" is not found inside "110"."""
    said = f" {comparable(text)} "
    parts = [comparable(part) for part in quote.split("\n")]
    return all(part and f" {part} " in said for part in parts)


def _is_allowed(asked: PlaybookField, value: object, called_on: date) -> bool:
    try:
        match asked, value:
            case ((TextField() | ChoiceField() | AddressField()), str()):
                asked.check(value, called_on)
            case NumberField(), int() | float():
                asked.check(value, called_on)
            case DateField(), str():
                asked.check(date.fromisoformat(value), called_on)
            case LineItemsField(), dict():
                quantity = LineItem.model_validate(value).item_quantity
                if quantity is None or quantity < 1 or quantity != int(quantity):
                    return False
                asked.check([int(quantity)], called_on)
            case _:
                return False
    except InvalidInput:
        return False
    return True


def _was_said(asked: PlaybookField, value: object, heard: str, called_on: date) -> bool:
    match asked, value:
        case NumberField(), int() | float():
            return value in numbers_in(heard)
        case DateField(), str():
            return date_was_said(date.fromisoformat(value), heard, called_on)
        case LineItemsField(), dict():
            item = LineItem.model_validate(value)
            words = f"{item.name} {item.unit or ''}"
            return item.spoken_amount in numbers_in(heard) and _words_in(words, heard)
        case ((TextField() | AddressField()), str()):
            return _words_in(value, heard)
        case _:
            return True  # An option is our own wording, so only Prism can judge it.


def _words_in(value: str, heard: str) -> bool:
    return set(comparable(value).split()) <= set(comparable(heard).split())


def _names_a_place(value: object) -> bool:
    """ "Same as last time" points at another call, and one word is only an area."""
    words = words_of(str(value))
    return len([word for word in words if word[0].isalnum()]) > 1 and not set(words) & _AS_BEFORE


def _changed_later(asked: PlaybookField, value: object, exchange: Exchange) -> bool:
    number: float | None = None
    if isinstance(asked, AddressField):
        # "House 12, no, 14"
        return any(_was_replaced(each, exchange) for each in numbers_in(str(value)))
    if isinstance(value, dict):
        item = LineItem.model_validate(value)
        number = item.spoken_amount
        if item.name and any(_is_refused(item.name, line.text) for line in exchange.later):
            return True
    elif isinstance(value, int | float):
        number = value
    return number is not None and _was_replaced(number, exchange)


def _is_refused(name: str, text: str) -> bool:
    """ "शर्ट नहीं, सर्फ" or "cancel the shirt". Punctuation ends what a "no" is about."""
    wanted, words = words_of(name), words_of(text)
    size = len(wanted)
    for start in range(len(words) - size + 1):
        if words[start : start + size] == wanted:
            end = start + size
            before = _until_mark(words[max(0, start - 2) : start][::-1])
            if before & _NO_BEFORE or _until_mark(words[end : end + 2]) & _NO:
                return True
    return False


def _until_mark(words: Sequence[str]) -> set[str]:
    near = set()
    for word in words:
        if not word[0].isalnum():
            break
        near.add(word)
    return near


def _was_replaced(number: float, exchange: Exchange) -> bool:
    """A correction to another number, in the cited lines or in one that nothing cites."""
    words = words_of("\n".join(line.text for line in exchange.from_contact))
    for at in (at for at, word in enumerate(words) if word in _CHANGE):
        before, after = (numbers_in(" ".join(part)) for part in (words[:at], words[at:]))
        if number in before and after and number not in after:
            return True
    return any(
        line.id not in exchange.cited_anywhere
        and word_set(line.text) & _CHANGE
        and numbers_in(line.text) - {number}
        for line in exchange.later
    )
