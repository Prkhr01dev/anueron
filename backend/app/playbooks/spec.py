import re
from collections.abc import Hashable, Sequence
from datetime import date, timedelta
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, Field, FiniteFloat, StringConstraints, model_validator

from app.core.errors import InvalidInput
from app.core.fields import FieldType
from app.core.language import Language
from app.core.roles import StaffRole
from app.core.schemas import Schema
from app.playbooks.text import PlainText

PlaybookKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9-]{1,49}$")]
Identifier = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,49}$")]


# Spoken inside the AI notice, so it cannot start a sentence of its own there.
def _is_one_name(text: str) -> str:
    if re.search(r"[.,:;!?।…]", text):
        raise ValueError("must not contain punctuation such as a full stop or a comma")
    return text


BusinessName = Annotated[PlainText, StringConstraints(max_length=60), AfterValidator(_is_one_name)]
EventName = Annotated[str, StringConstraints(pattern=r"^[a-z_]{1,40}\.[a-z_]{1,40}$")]


def _distinct[T: Hashable](values: list[T]) -> list[T]:
    _require_unique("value", values)
    return values


Distinct = AfterValidator(_distinct)


class Direction(StrEnum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"
    BOTH = "both"


class Recipient(StrEnum):
    OWNER = "owner"
    CONTACT = "contact"


MAX_ADDRESS = 500


class _Question(Schema):
    key: Identifier
    ask: PlainText
    required: bool = False


class TextField(_Question):
    type: Literal[FieldType.TEXT]
    max_length: Annotated[int, Field(ge=1, le=2000)] = 500

    def check(self, value: str, _: date) -> None:
        if len(value) > self.max_length:
            raise InvalidInput(f"The playbook allows at most {self.max_length} characters.")


class NumberField(_Question):
    type: Literal[FieldType.NUMBER]
    min: FiniteFloat
    max: FiniteFloat

    @model_validator(mode="after")
    def _range_is_not_empty(self) -> Self:
        if self.min >= self.max:
            raise ValueError("min must be less than max")
        return self

    def check(self, value: float, _: date) -> None:
        if not self.min <= value <= self.max:
            raise InvalidInput(f"The playbook allows {self.min:g} to {self.max:g}.")


class ChoiceField(_Question):
    type: Literal[FieldType.CHOICE]
    options: Annotated[list[PlainText], Field(min_length=2, max_length=20), Distinct]

    def check(self, value: str, _: date) -> None:
        if value not in self.options:
            raise InvalidInput("The playbook does not offer this choice.")


class DateField(_Question):
    type: Literal[FieldType.DATE]
    within_days: Annotated[int, Field(ge=1, le=365)] = 90
    """The latest acceptable date, counted from the day of the call."""

    def check(self, value: date, called_on: date) -> None:
        if not called_on <= value <= called_on + timedelta(days=self.within_days):
            raise InvalidInput(
                f"The playbook allows dates up to {self.within_days} days after the call."
            )


class LineItemsField(_Question):
    type: Literal[FieldType.LINE_ITEMS]
    max_items: Annotated[int, Field(ge=1, le=50)] = 20
    max_quantity: Annotated[int, Field(ge=1, le=100_000)] = 1000

    def check(self, value: Sequence[int], _: date) -> None:
        if len(value) > self.max_items:
            raise InvalidInput(f"The playbook allows at most {self.max_items} products.")
        if any(abs(quantity) > self.max_quantity for quantity in value):
            raise InvalidInput(f"The playbook allows at most {self.max_quantity} of a product.")


class AddressField(_Question):
    """Where something should go. An action that delivers takes it without being told to."""

    type: Literal[FieldType.ADDRESS]

    def check(self, value: str, _: date) -> None:
        if len(value) > MAX_ADDRESS:
            raise InvalidInput(f"An address may have at most {MAX_ADDRESS} characters.")


PlaybookField = Annotated[
    TextField | NumberField | ChoiceField | DateField | LineItemsField | AddressField,
    Field(discriminator="type"),
]


class ActionRule(Schema):
    use: Identifier
    source: Annotated[Identifier, Field(alias="from")]
    approve: StaffRole


class NotifyRule(Schema):
    on: EventName
    to: Annotated[list[Recipient], Field(min_length=1), Distinct]
    template: Identifier


class PlaybookSpec(Schema):
    key: PlaybookKey
    name: PlainText
    business_name: BusinessName
    direction: Direction
    goal: PlainText
    # The first language is the one the opening line is written in.
    languages: Annotated[list[Language], Field(min_length=1), Distinct]
    opening: PlainText
    hand_over_when: Annotated[list[PlainText], Field(min_length=1, max_length=10)]
    fields: Annotated[list[PlaybookField], Field(min_length=1, max_length=20)]
    actions: Annotated[list[ActionRule], Field(max_length=10, default_factory=list)]
    notify: Annotated[list[NotifyRule], Field(max_length=10, default_factory=list)]

    def source_of(self, action: str) -> PlaybookField | None:
        """The field an action takes its value from."""
        sources = {rule.use: rule.source for rule in self.actions}
        return next((field for field in self.fields if field.key == sources.get(action)), None)

    @model_validator(mode="after")
    def _references_are_consistent(self) -> Self:
        _require_unique("field", [field.key for field in self.fields])
        _require_unique("action", [action.use for action in self.actions])
        keys = {field.key for field in self.fields}
        for index, action in enumerate(self.actions):
            if action.source not in keys:
                raise ValueError(f"actions.{index}.from must name one of the fields")
        return self


def _require_unique(what: str, keys: Sequence[Hashable]) -> None:
    if len(set(keys)) != len(keys):
        raise ValueError(f"each {what} may appear only once")
