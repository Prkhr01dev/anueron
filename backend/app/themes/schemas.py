from uuid import UUID

from app.core.schemas import Schema


class ThemeCount(Schema):
    label: str
    """Written by a model. The count is the server's."""
    count: int
    call_ids: list[UUID]


class QuestionThemes(Schema):
    """What came up in the open answers to one question, once there are at least five."""

    playbook_id: UUID
    playbook: str
    field_key: str
    question: str
    sample_size: int
    themes: list[ThemeCount]
    """The most common first. No answer is in two of them."""
    ungrouped_count: int
    """Answers that fit no theme. With the themes, they add up to `sample_size`."""
    not_read_count: int
    """Verified answers of the same day that this grouping has not seen yet."""
