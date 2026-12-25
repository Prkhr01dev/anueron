from uuid import UUID

from app.calls.models import Speaker
from app.core.schemas import Schema
from app.evidence.models import ReviewReason, ValueStatus


class Quote(Schema):
    utterance_id: UUID
    speaker: Speaker
    text: str


class CapturedValue(Schema):
    field_key: str
    item_index: int
    status: ValueStatus
    value: object | None
    quotes: list[Quote]


class CheckedValue(CapturedValue):
    id: UUID
    review_reason: ReviewReason | None
    """Why a person must look at it. Null unless `status` is `needs_review`."""


class LineItem(Schema):
    """One thing the contact asked for: the words used, and the catalogue entry they mean."""

    name: str | None = None
    quantity: float | None = None
    unit: str | None = None
    item_id: UUID | None = None
    item: str | None = None
