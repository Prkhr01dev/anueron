from typing import Annotated
from uuid import UUID

from pydantic import (
    PositiveInt,
    ValidationError,
    ValidatorFunctionWrapHandler,
    WrapValidator,
    computed_field,
)

from app.core.schemas import Schema, UtcDatetime
from app.playbooks.disclosure import spoken_opening
from app.playbooks.spec import PlaybookKey, PlaybookSpec


class SeenVersion(Schema):
    """What the owner was looking at. A revision alone would not notice a newer version."""

    version: PositiveInt
    revision: PositiveInt


class DraftEdit(SeenVersion):
    spec: PlaybookSpec


def _or_none(value: object, validate: ValidatorFunctionWrapHandler) -> object:
    try:
        return validate(value)
    except ValidationError:
        return None


class PlaybookSummary(Schema):
    id: UUID
    key: PlaybookKey
    name: str
    published_version: int | None
    has_draft: bool
    spec: Annotated[PlaybookSpec | None, WrapValidator(_or_none)]
    """The live version, or the draft while nothing is live. Null when it no longer validates,
    so that one outdated playbook does not hide the others."""


class VersionDetail(SeenVersion):
    spec: PlaybookSpec
    published_at: UtcDatetime | None

    @computed_field  # type: ignore[prop-decorator]  # mypy cannot decorate a property
    @property
    def spoken_opening(self) -> str:
        return spoken_opening(self.spec)


class PlaybookDetail(Schema):
    id: UUID
    key: PlaybookKey
    name: str
    versions: list[VersionDetail]
