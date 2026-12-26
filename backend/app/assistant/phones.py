"""Phone numbers in a conversation: hidden from the model, sealed in the database."""

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import partial

from app.core.config import Settings
from app.core.phone import SealedPhone, open_phone, seal_phone
from app.evidence.phones import phone_spans

TOKEN = re.compile(r"\[P(\d{1,4})\]")


@dataclass
class PhoneBook:
    """The numbers of one conversation, in the order in which they were typed."""

    numbers: list[str] = field(default_factory=list)

    def hide(self, text: str) -> str:
        """`text` with a token such as `[P1]` in place of each number."""
        parts, at = [], 0
        for start, end in phone_spans(text):
            parts += [text[at:start], self._token(text[start:end])]
            at = end
        return "".join([*parts, text[at:]])

    def swap(self, text: str) -> str:
        """Like `hide`, for text that code wrote. It can hold only the numbers known here."""
        for at, number in enumerate(self.numbers, start=1):
            text = text.replace(number, f"[P{at}]")
        return text

    def restore(self, text: str) -> str:
        return TOKEN.sub(self._number, text)

    def seal(self, settings: Settings) -> list[SealedPhone]:
        return [seal_phone(number, settings) for number in self.numbers]

    def _token(self, number: str) -> str:
        if number not in self.numbers:
            self.numbers.append(number)
        return f"[P{self.numbers.index(number) + 1}]"

    def _number(self, token: re.Match[str]) -> str:
        at = int(token[1])
        return self.numbers[at - 1] if 0 < at <= len(self.numbers) else token[0]


def unsealed(encrypted: Iterable[bytes], hashes: Iterable[bytes], settings: Settings) -> PhoneBook:
    opened = partial(open_phone, settings=settings)
    return PhoneBook([opened(*sealed) for sealed in zip(encrypted, hashes, strict=True)])
