from collections.abc import Awaitable, Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Proposal
from app.core.db import JsonObject
from app.core.fields import PERSONAL, FieldType
from app.core.schemas import Schema


class Effect(Schema):
    """One quantity that approval would change, in the order of the request's own lines."""

    item_id: UUID
    label: str
    unit: str
    before: int
    after: int


class Preview(Schema):
    effects: list[Effect]
    warnings: list[str]


@dataclass(frozen=True)
class ActionDefinition[Input: Schema]:
    key: str
    purpose: str
    """What approving it does, in one line, for the model that drafts playbooks."""
    accepts: FieldType
    emits: str
    """The event raised once a person approves the action."""
    input: type[Input]
    value: Callable[[Input], Any]
    """The part that the playbook field's own limits apply to: text, a date or quantities."""
    propose: Callable[[Sequence[object]], JsonObject]
    """The payload for a call's values, in their order. Whatever is unknown stays null."""
    describe: Callable[[AsyncSession, Sequence[Input]], Awaitable[Sequence[str | None]]]
    """What each one asks for, in one line, for lists and for the messages that announce it.

    Null when it names something that is not in the catalogue. Takes several, so a list of
    requests costs one query."""
    preview: Callable[[AsyncSession, Proposal, Input], Awaitable[Preview]] | None = None
    execute: Callable[[AsyncSession, UUID, Input], Awaitable[None]] | None = None
    """Runs inside the approval's transaction. None when the approval is itself the result."""
    mentions: Callable[[str], ColumnElement[bool]] | None = None
    """Which of its requests a search for this text finds, apart from the contact's name."""
    also: Mapping[str, FieldType] = field(default_factory=dict)
    """Optional parts of the payload that come from the playbook's first question of that type."""

    @property
    def personal(self) -> list[str]:
        """The parts to clear when a call is deleted, although the rest may stay."""
        return [part for part, type_ in self.also.items() if type_ in PERSONAL]


class ActionRegistry:
    """The fixed list of things a playbook may propose. Business packages supply the entries."""

    def __init__(self, definitions: Iterable[ActionDefinition[Any]]) -> None:
        self._by_key: dict[str, ActionDefinition[Any]] = {}
        for definition in definitions:
            if definition.key in self._by_key:
                raise ValueError(f"Action {definition.key} is registered twice")
            self._by_key[definition.key] = definition

    def __iter__(self) -> Iterator[str]:
        return iter(self._by_key)

    def __getitem__(self, key: str) -> ActionDefinition[Any]:
        return self._by_key[key]

    def get(self, key: str) -> ActionDefinition[Any] | None:
        return self._by_key.get(key)
