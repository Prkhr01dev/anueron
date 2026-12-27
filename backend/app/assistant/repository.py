from uuid import UUID

from sqlalchemy import delete, select, true
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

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


async def chats(session: AsyncSession, user_id: UUID, page: PageRequest) -> Slice[AnyRow]:
    """The first message of each chat, and when it was last used. The one used last first.

    A chat's last message stands for it, so its ID marks where to continue.
    """
    mine = select(AssistantMessage).where(AssistantMessage.user_id == user_id)
    chat = AssistantMessage.chat_id
    last = aliased(
        AssistantMessage,
        mine.ext(distinct_on(chat)).order_by(chat, AssistantMessage.id.desc()).subquery(),
    )
    # Read for the chats of this page only.
    first = aliased(
        AssistantMessage,
        mine.where(chat == last.chat_id).order_by(AssistantMessage.id).limit(1).lateral(),
    )
    statement = select(
        last.id,
        last.chat_id,
        last.created_at.label("last_at"),
        first.text,
        first.phones_encrypted,
        first.phones_hash,
    ).join(first, true())
    return await paginate(session, statement, last.id, page)


async def delete_chat(session: AsyncSession, user_id: UUID, chat_id: UUID) -> bool:
    """False when this person has no such chat."""
    statement = delete(AssistantMessage).where(
        AssistantMessage.user_id == user_id, AssistantMessage.chat_id == chat_id
    )
    deleted = await session.execute(statement.returning(AssistantMessage.id))
    return deleted.first() is not None
