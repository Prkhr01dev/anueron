from math import isfinite
from typing import Self
from uuid import UUID

from app.calls.models import Speaker, Utterance
from app.core.fields import FieldType
from app.core.schemas import Schema
from app.core.units import DOZEN, is_dozen
from app.evidence.models import ReviewReason, ValueStatus


class Quote(Schema):
    utterance_id: UUID
    speaker: Speaker
    text: str
    start_ms: int
    end_ms: int

    @classmethod
    def of(cls, said: Utterance) -> Self:
        return cls(
            utterance_id=said.id,
            speaker=said.speaker,
            text=said.text,
            start_ms=said.start_ms,
            end_ms=said.end_ms,
        )


class CapturedValue(Schema):
    field_key: str
    item_index: int
    status: ValueStatus
    value: object | None
    quotes: list[Quote]


class CheckedValue(CapturedValue):
    id: UUID
    type: FieldType | None
    """The kind of its question in the playbook of the call."""
    review_reason: ReviewReason | None
    """Why a person must look at it. Null unless `status` is `needs_review`."""


class LineItem(Schema):
    """One thing the contact asked for: the words used, and the catalogue entry they mean."""

    name: str | None = None
    quantity: float | None = None
    unit: str | None = None
    item_id: UUID | None = None
    item: str | None = None
    factor: int | None = 1
    """How many of the entry's own unit make one of the unit said. Null when it is not certain."""

    @property
    def item_quantity(self) -> float | None:
        """In the unit of the catalogue entry. Null when a person must ask."""
        if self.quantity is None or self.factor is None:
            return None
        amount = round(self.quantity * self.factor, 6)
        if not isfinite(amount):
            return None
        return int(amount) if amount.is_integer() else amount

    @property
    def spoken_amount(self) -> float | None:
        """As `numbers_in` reads it: "two dozen" is heard as 24."""
        if self.quantity is None:
            return None
        return self.quantity * DOZEN if is_dozen(self.unit) else self.quantity
