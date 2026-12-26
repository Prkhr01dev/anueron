from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.assistant.models import AssistantMessage
from app.core.paging import AnyRow, PageRequest, Slice, paginate


async def messages(
    session: AsyncSession, user_id: UUID, chat_id: UUID, page: PageRequest
) -> Slice[AnyRow]:
    """Of one chat, and only if it is this person's."""
    statement = select(AssistantMessage.id, AssistantMessage).where(
        AssistantMessage.user_id == user_id, AssistantMessage.chat_id == chat_id
    )
    return await paginate(session, statement, AssistantMessage.id, page)


async def newest_chat(session: AsyncSession, user_id: UUID) -> UUID | None:
    statement = select(AssistantMessage.chat_id).where(AssistantMessage.user_id == user_id)
    return await session.scalar(statement.order_by(AssistantMessage.id.desc()).limit(1))


async def has_chat(session: AsyncSession, user_id: UUID, chat_id: UUID) -> bool:
    statement = select(AssistantMessage.id).where(
        AssistantMessage.user_id == user_id, AssistantMessage.chat_id == chat_id
    )
    return await session.scalar(statement.limit(1)) is not None


async def chats(session: AsyncSession, user_id: UUID, limit: int) -> Sequence[AnyRow]:
    """The first message of each chat, and when it was last used. The newest first."""
    mine = AssistantMessage.user_id == user_id
    used = (
        select(AssistantMessage.chat_id, func.max(AssistantMessage.created_at).label("last_at"))
        .where(mine)
        .group_by(AssistantMessage.chat_id)
        .subquery()
    )
    first = (
        select(AssistantMessage)
        .where(mine)
        .ext(distinct_on(AssistantMessage.chat_id))
        .order_by(AssistantMessage.chat_id, AssistantMessage.id)
        .subquery()
    )
    statement = (
        select(first.c.text, first.c.phones_encrypted, first.c.phones_hash, used)
        .join(used, used.c.chat_id == first.c.chat_id)
        .order_by(used.c.last_at.desc())
        .limit(limit)
    )
    return (await session.execute(statement)).all()


async def delete_chat(session: AsyncSession, user_id: UUID, chat_id: UUID) -> bool:
    """False when this person has no such chat."""
    statement = delete(AssistantMessage).where(
        AssistantMessage.user_id == user_id, AssistantMessage.chat_id == chat_id
    )
    deleted = await session.execute(statement.returning(AssistantMessage.id))
    return deleted.first() is not None
