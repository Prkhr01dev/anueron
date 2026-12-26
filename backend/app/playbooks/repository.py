from collections.abc import Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Row, func, select
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, aggregate_order_by
from sqlalchemy.ext.asyncio import AsyncSession

from app.playbooks.models import Playbook, PlaybookVersion

Summary = Row[UUID, str, str, int | None, bool, Any]


async def summaries(session: AsyncSession) -> Sequence[Summary]:
    published = PlaybookVersion.published_at.is_not(None)
    statement = (
        select(
            Playbook.id,
            Playbook.key,
            Playbook.name,
            func.max(PlaybookVersion.version).filter(published).label("published_version"),
            func.bool_or(~published).label("has_draft"),
            # The live version, or the draft while nothing is live.
            func.array_agg(
                aggregate_order_by(
                    PlaybookVersion.spec, published.desc(), PlaybookVersion.version.desc()
                ),
                type_=ARRAY(JSONB),
            )[1].label("spec"),
        )
        .join(PlaybookVersion, PlaybookVersion.playbook_id == Playbook.id)
        .group_by(Playbook.id)
        .order_by(Playbook.name)
    )
    return (await session.execute(statement)).all()


async def playbook(session: AsyncSession, playbook_id: UUID) -> Playbook | None:
    return await session.get(Playbook, playbook_id)


async def lock_playbook(session: AsyncSession, playbook_id: UUID) -> Playbook | None:
    """Edits and publishing take this lock, so two owners act one after the other."""
    return await session.get(Playbook, playbook_id, with_for_update=True)


async def versions(session: AsyncSession, playbook_id: UUID) -> Sequence[PlaybookVersion]:
    """Newest first."""
    statement = (
        select(PlaybookVersion)
        .where(PlaybookVersion.playbook_id == playbook_id)
        .order_by(PlaybookVersion.version.desc())
    )
    return (await session.scalars(statement)).all()


async def version(session: AsyncSession, playbook_id: UUID, number: int) -> PlaybookVersion | None:
    return await session.scalar(
        select(PlaybookVersion).where(
            PlaybookVersion.playbook_id == playbook_id, PlaybookVersion.version == number
        )
    )


async def newest_published(
    session: AsyncSession, playbook_id: UUID, at: datetime
) -> PlaybookVersion | None:
    """The version in force at that time, so a late webhook finds what the caller heard."""
    return await session.scalar(
        select(PlaybookVersion)
        .where(PlaybookVersion.playbook_id == playbook_id, PlaybookVersion.published_at <= at)
        .order_by(PlaybookVersion.version.desc())
        .limit(1)
    )
