from enum import StrEnum
from uuid import UUID

from app.core.schemas import Schema, UtcDatetime
from app.evidence.schemas import Quote


class OptOutEffect(StrEnum):
    STOPPED = "stopped"
    TEST_CALL = "test_call"  # one of us spoke in the browser, not the contact
    NUMBER_UNKNOWN = "number_unknown"  # withheld, or the contact has since been deleted


class HeardOptOut(Schema):
    is_certain: bool
    """If not, a person should listen. The number is stopped either way."""
    quotes: list[Quote]


class CallOptOut(HeardOptOut):
    effect: OptOutEffect


class ContactOptOut(HeardOptOut):
    call_id: UUID
    started_at: UtcDatetime | None


class ContactOptOuts(Schema):
    items: list[ContactOptOut]
