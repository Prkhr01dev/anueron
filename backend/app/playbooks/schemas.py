from uuid import UUID

from pydantic import PositiveInt, computed_field

from app.core.schemas import Schema, UtcDatetime
from app.playbooks.disclosure import spoken_opening
from app.playbooks.spec import PlaybookKey, PlaybookSpec


class SeenVersion(Schema):
    """What the owner was looking at. A revision alone would not notice a newer version."""

    version: PositiveInt
    revision: PositiveInt


class DraftEdit(SeenVersion):
    spec: PlaybookSpec


class PlaybookSummary(Schema):
    id: UUID
    key: PlaybookKey
    name: str
    published_version: int | None
    has_draft: bool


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
