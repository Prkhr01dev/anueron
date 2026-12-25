from datetime import date, datetime
from typing import Annotated, Self
from uuid import UUID

from pydantic import AfterValidator, BeforeValidator, model_validator

from app.contacts.models import ConsentPurpose, ContactKind
from app.core.csv_import import SheetText
from app.core.language import Language
from app.core.phone import normalise_phone, without_phone
from app.core.schemas import IST, Schema
from app.core.search import SearchRequest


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


class ContactRow(Schema):
    name: ContactText | None = None
    kind: ContactKind
    language: Language | None = None
    phone: Annotated[str, AfterValidator(normalise_phone)]
    consent_calling: bool = False
    consent_whatsapp: bool = False
    consent_date: (
        Annotated[date, BeforeValidator(_iso_date), AfterValidator(_not_in_future)] | None
    ) = None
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


class ContactFilter(SearchRequest):
    kind: ContactKind | None = None
    is_suppressed: bool | None = None


class ContactSummary(Schema):
    id: UUID
    kind: ContactKind
    name: str | None
    language: str | None
    phone_last4: str
    consents: list[ConsentPurpose]
    is_suppressed: bool
