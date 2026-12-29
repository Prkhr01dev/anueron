"""The checks that need no model: is the value really in the words it cites, and allowed?

Each one errs towards a person. A value that passes here still has to pass Prism.
"""

from collections.abc import Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from itertools import pairwise
from uuid import UUID

from app.calls.models import Speaker, Utterance
from app.core.errors import InvalidInput
from app.core.text import comparable
from app.core.units import DOZEN, NOT_PIECES, is_piece, same_unit
from app.core.words import word_forms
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
# What the agent says when it takes something off. "नहीं" is not here: "चीनी नहीं रखते" does not.
_REMOVED = word_set("हटा हटाया हटाई हटाए हटाकर कैंसल कैंसिल hata hataya hatayi hatakar")
# "निकाल दिए" may also mean put aside for the customer, so it only brings in a person.
_MAYBE_REMOVED = _REMOVED | word_set("निकाल nikal")
_REMOVED_BEFORE = word_set("removed cancelled canceled")
_NOT = word_set("नहीं नही ना मत no not nahi nahin nahee mat")
_AS_BEFORE = word_set(
    "वही वहीं पुराना पुराने पुरानी पिछला पिछले पिछली हमेशा same usual previous last before earlier "
    "wahi vahi purana purane pichla pichle hamesha"
)
# These come before the thing they refuse, as in "no shirt" or "without soap".
_NO_BEFORE = word_set("no not cancel remove without बिना")
_OTHER_UNITS = word_set(NOT_PIECES)
# "इस बार", "can I get" and "more than": these count only right after a number.
_ALSO_ORDINARY = word_set("बार can than")
_HOW_MANY = word_set("कितने कितना कितनी kitne kitna kitni many much")
_AND = word_set("और and aur")
_BETWEEN = word_set("- – या से or to ya se")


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

    @property
    def replies(self) -> Iterator[Utterance]:
        """The agent's lines after the first cited one of the contact.

        "जी, चीनी हटा दी" may be the only sign: on 28 Dec 2026 the contact's own "चीनी नहीं चाहिए"
        was written down as another word.
        """
        first = self.from_contact[0].seq
        return (line for line in self.lines if line.speaker is Speaker.AGENT and line.seq > first)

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
                return _agrees(line, read_back)
        return False


def _agrees(reply: Utterance, read_back: Utterance) -> bool:
    words = word_set(reply.text)
    only_repeats = numbers_in(reply.text) <= numbers_in(read_back.text)
    return bool(words & _YES) and not words & _CHANGE and only_repeats


def was_taken_off(
    name: str | None,
    all_names: Sequence[str | None],
    lines: Sequence[Utterance],
    cited: Collection[UUID],
) -> bool:
    """The agent said that it took this off, the contact agreed at once, and nobody named it again.

    Anything less is for a person: `find_problem` then says that it changed later.
    """
    if not name:
        return False
    # "साड़ी हटा दी" may be about the silk one or the cotton one.
    if sum(bool(_places(name, words_of(each or ""))) for each in all_names) != 1:
        return False
    asked = [line.seq for line in lines if line.id in cited and line.speaker is Speaker.CONTACT]
    if not asked:
        return False
    naming = [line for line in lines if _places(name, words_of(line.text))]
    last = naming[-1] if naming else None
    if last is None or last.speaker is not Speaker.AGENT or last.seq < min(asked):
        return False
    words = words_of(last.text)
    start, end = _places(name, words)[-1]
    says_so = _until_mark(words[max(0, start - 2) : start][::-1]) & _REMOVED_BEFORE or (
        _until_mark(words[end : end + 1]) & _REMOVED
    )
    reply = next((line for line in lines if line.seq > last.seq), None)
    return bool(
        says_so
        and not set(words) & _NOT
        and reply
        and reply.speaker is Speaker.CONTACT
        and _agrees(reply, last)
    )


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
    if isinstance(asked, LineItemsField) and _may_be_another_unit(value, exchange):
        return ReviewReason.UNIT_UNCLEAR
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
            return (
                item.spoken_amount in numbers_in(heard)
                and _name_in(item.name or "", heard)
                # "10 shirts" says pieces without the word. `_may_be_another_unit` looks further.
                and (item.unit is None or is_piece(item.unit) or _unit_in(item.unit, heard))
            )
        case ((TextField() | AddressField()), str()):
            return _words_in(value, heard)
        case _:
            return True  # An option is our own wording, so only Prism can judge it.


def _words_in(value: str, heard: str) -> bool:
    return set(comparable(value).split()) <= set(comparable(heard).split())


def _name_in(name: str, heard: str) -> bool:
    """One thing or several, and also in "10shirts", as speech recognition may write it."""
    said = [word_forms(word) for word in words_of(heard)]
    return all(
        any(word_forms(word) & forms for forms in said)
        for word in words_of(name)
        if word[0].isalnum()
    )


def _unit_in(unit: str, heard: str) -> bool:
    """The word itself or another for the same unit, such as "packet" for "पैकेट"."""
    words = words_of(heard)
    return set(words_of(unit)) <= set(words) or any(same_unit(unit, word) for word in words)


def _may_be_another_unit(value: object, exchange: Exchange) -> bool:
    """A count without a unit means pieces, unless the call has a sign that it does not.

    A range such as "दस-बारह" settles nothing either.

    The model may leave out "packet", or write "piece" because the agent said so.
    """
    item = LineItem.model_validate(value)
    if item.unit and not (is_piece(item.unit) and not _unit_in(item.unit, exchange.heard)):
        return False
    name = item.name or ""
    if any(item.quantity in pair for pair in _ranges(exchange.from_contact)):
        return True
    amounts = {item.quantity, (item.quantity or 0) * DOZEN}
    if any(
        numbers_in(" ".join(part)) & amounts or _places(name, part)
        for part in _in_another_unit(exchange.lines, name)
    ):
        return True
    # After "दस पैकेट... नहीं, बारह" it is still packets.
    cited = exchange.from_contact
    if any(word_set(line.text) & _CHANGE for line in cited) and _in_another_unit(cited, name):
        return True
    return any(_HOW_MANY & set(part) for part in _in_another_unit(_questions(exchange), name))


def _ranges(lines: Sequence[Utterance]) -> Iterator[set[float]]:
    """ "दस-बारह" or "ten or twelve": two amounts side by side, and neither is settled."""
    for line in lines:
        words = [word for word in words_of(line.text) if word not in _BETWEEN]
        for one, other in pairwise(words):
            if (
                numbers_in(one)
                and numbers_in(other)
                and len(both := numbers_in(f"{one} {other}")) > 1
            ):
                yield both


def _questions(exchange: Exchange) -> list[Utterance]:
    """What the agent said right before each cited line of the contact."""
    found: list[Utterance] = []
    turn: list[Utterance] = []
    for line in exchange.lines:
        if line.speaker is Speaker.AGENT:
            turn.append(line)
            continue
        if line.id in exchange.quotes:
            found += turn
        turn = []
    return found


def _in_another_unit(lines: Sequence[Utterance], name: str) -> list[list[str]]:
    """The parts of what was said that count in something else than pieces.

    A unit right after a pause, or as the answer to a question, belongs to what came before it.
    """
    units = _OTHER_UNITS - set(words_of(name))
    parts: list[list[str]] = [[]]
    ended = False
    for word in words_of(" , ".join(line.text for line in lines)):
        if word in _AND or not word[0].isalnum():
            ended = True
            continue
        if ended and word not in units:
            parts.append([])
        parts[-1].append(word)
        ended = False
    return [
        part
        for part in parts
        if any(
            word in units
            and (
                word not in _ALSO_ORDINARY or numbers_in(" ".join(part[max(0, at - 1) : at])) - {1}
            )
            for at, word in enumerate(part)
        )
    ]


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
        if item.name and (
            any(_is_refused(item.name, line.text) for line in exchange.later)
            or any(
                _is_near(item.name, line.text, _REMOVED_BEFORE, _MAYBE_REMOVED)
                for line in exchange.replies
            )
        ):
            return True
    elif isinstance(value, int | float):
        number = value
    return number is not None and _was_replaced(number, exchange)


def _is_refused(name: str, text: str) -> bool:
    """ "शर्ट नहीं, सर्फ" or "cancel the shirt"."""
    return _is_near(name, text, _NO_BEFORE, _NO)


def _is_near(name: str, text: str, before: frozenset[str], after: frozenset[str]) -> bool:
    """One of these words within two of the name. Punctuation ends what a word is about."""
    words = words_of(text)
    return any(
        _until_mark(words[max(0, start - 2) : start][::-1]) & before
        or _until_mark(words[end : end + 2]) & after
        for start, end in _places(name, words)
    )


def _places(name: str, words: Sequence[str]) -> list[tuple[int, int]]:
    """Where the name starts and ends, as one thing or several: "blanket" is in "the blankets"."""
    wanted = [word_forms(word) for word in words_of(name)]
    size = len(wanted)
    return [
        (start, start + size)
        for start in range(len(words) - size + 1)
        if size
        and all(
            forms & word_forms(word)
            for forms, word in zip(wanted, words[start : start + size], strict=True)
        )
    ]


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
