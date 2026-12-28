from collections.abc import Mapping
from datetime import date, datetime
from typing import Annotated, Self
from uuid import UUID

from pydantic import AfterValidator, BeforeValidator, Field, StringConstraints, model_validator

from app.calls.selection import CallDay
from app.contacts.models import ConsentPurpose, ContactKind
from app.core.imports import SheetText
from app.core.language import Language
from app.core.paging import PageRequest
from app.core.phone import normalise_phone, without_phone
from app.core.schemas import IST, Schema
from app.core.search import SearchFilter
from app.core.spreadsheets import ChosenRows
from app.core.text import comparable


def _said_as(words: Mapping[str, str]) -> BeforeValidator:
    """The same word in Hindi or Hinglish. Any other text is left for the field to refuse."""
    known = {comparable(word): value for word, value in words.items()}
    return BeforeValidator(
        lambda value: known.get(comparable(value), value) if isinstance(value, str) else value
    )


_KINDS = {kind.value: kind.value for kind in ContactKind} | {
    "दुकान": "shop",
    "dukan": "shop",
    "dukaan": "shop",
    "डीलर": "dealer",
    "ग्राहक": "customer",
    "grahak": "customer",
    "मालिक": "owner",
    "malik": "owner",
}
_LANGUAGES = {
    "hindi": "hi-IN",
    "हिंदी": "hi-IN",
    "हिन्दी": "hi-IN",
    "english": "en-IN",
    "अंग्रेज़ी": "en-IN",
    "angrezi": "en-IN",
}
_ANSWERS = {
    "हाँ": "yes",
    "हां": "yes",
    "haan": "yes",
    "नहीं": "no",
    "nahi": "no",
    "nahin": "no",
}
Agreed = Annotated[bool, _said_as(_ANSWERS)]


def _iso_date(value: object) -> date:
    """Stricter than Pydantic, which would read 20261225 as seconds since 1970."""
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").replace(tzinfo=IST).date()
    except ValueError:
        raise ValueError("must be a date like 2026-12-25") from None


def _not_in_future(value: date) -> date:
    if value > datetime.now(IST).date():
        raise ValueError("must not be in the future")
    return value


ContactText = Annotated[SheetText, AfterValidator(without_phone)]
ConsentDay = Annotated[date, BeforeValidator(_iso_date), AfterValidator(_not_in_future)]


class ContactRow(Schema):
    name: ContactText | None = None
    kind: Annotated[ContactKind, _said_as(_KINDS)]
    language: Annotated[Language | None, _said_as(_LANGUAGES)] = None
    phone: Annotated[str, AfterValidator(normalise_phone)]
    consent_calling: Agreed = False
    consent_whatsapp: Agreed = False
    consent_date: ConsentDay | None = None
    consent_method: ContactText | None = None

    @model_validator(mode="after")
    def _consent_has_proof(self) -> Self:
        if self.purposes and not (self.consent_date and self.consent_method):
            raise ValueError("consent needs both consent_date and consent_method")
        return self

    @property
    def purposes(self) -> list[ConsentPurpose]:
        given = {
            ConsentPurpose.AI_CALL: self.consent_calling,
            ConsentPurpose.WHATSAPP: self.consent_whatsapp,
        }
        return [purpose for purpose, agreed in given.items() if agreed]


class ContactCriteria(SearchFilter):
    kind: ContactKind | None = None
    is_suppressed: bool | None = None
    first_call_from: CallDay | None = None
    first_call_to: CallDay | None = None
    """Days in India, both included, on which they called us for the first time."""
    stopped_from: CallDay | None = None
    stopped_to: CallDay | None = None
    """Days in India, both included, on which they asked us to stop."""


class ContactFilter(ContactCriteria, PageRequest):
    id: list[UUID] = Field(default_factory=list, max_length=100)
    """Only these people. Everyone when it is empty."""


class ContactExport(ContactCriteria, ChosenRows):
    pass


class NewName(Schema):
    name: Annotated[ContactText, StringConstraints(max_length=120)] | None
    """Null takes the name away."""
    seen_name: str | None
    """The name the person was looking at. If somebody changed it since, it stops."""


class ContactSummary(Schema):
    id: UUID
    kind: ContactKind
    name: str | None
    language: str | None
    phone_last4: str
    consents: list[ConsentPurpose]
    is_suppressed: bool
