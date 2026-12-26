from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Entity, JsonObject


class Playbook(Entity, Base):
    __tablename__ = "playbooks"
    __table_args__ = (UniqueConstraint("business_id", "key"),)

    key: Mapped[str]
    name: Mapped[str]
    """Of the version published last, or of the draft while nothing is published."""


class PlaybookVersion(Entity, Base):
    """A trigger rejects any change to a published version."""

    __tablename__ = "playbook_versions"
    __table_args__ = (
        UniqueConstraint("playbook_id", "version"),
        Index(
            "uq_playbook_versions_one_draft",
            "playbook_id",
            unique=True,
            postgresql_where=text("published_at IS NULL"),
        ),
        CheckConstraint("version > 0", name="version_positive"),
        CheckConstraint("revision > 0", name="revision_positive"),
        CheckConstraint(
            "(published_at IS NULL) = (published_by IS NULL)", name="published_at_and_by_together"
        ),
    )

    playbook_id: Mapped[UUID] = mapped_column(ForeignKey("playbooks.id"))
    version: Mapped[int]
    spec: Mapped[JsonObject]
    revision: Mapped[int] = mapped_column(default=1)
    published_at: Mapped[datetime | None]
    published_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
