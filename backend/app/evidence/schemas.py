from uuid import UUID

from app.calls.models import Speaker
from app.core.schemas import Schema
from app.evidence.models import ValueStatus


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
