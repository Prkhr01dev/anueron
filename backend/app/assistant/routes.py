from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status

from app.assistant.schemas import (
    AssistantExchange,
    AssistantReply,
    Chat,
    MessageQuery,
    NewMessage,
    Progress,
)
from app.assistant.service import Assistant
from app.core.limits import LimitsDep
from app.core.paging import Page, PageQuery, Slice
from app.identity.access import Staff

router = APIRouter(prefix="/assistant", tags=["assistant"])


def _assistant(request: Request) -> Assistant:
    assistant: Assistant = request.app.state.assistant
    return assistant


AssistantDep = Annotated[Assistant, Depends(_assistant)]


@router.get("/messages", response_model=Page[AssistantExchange])
async def list_messages(
    staff: Staff, assistant: AssistantDep, query: Annotated[MessageQuery, Query()]
) -> Slice[AssistantExchange]:
    """Of one chat, or of the one used last."""
    return await assistant.history(staff, query)


@router.post("/messages")
async def send_message(
    message: NewMessage, staff: Staff, assistant: AssistantDep, limits: LimitsDep
) -> AssistantReply:
    limits.assistant_by_user.hit(str(staff.id))
    return await assistant.send(staff, message)


@router.get("/progress")
async def read_progress(staff: Staff, assistant: AssistantDep) -> Progress:
    """What the assistant has begun for the person's message that has no answer yet."""
    return assistant.progress(staff)


@router.get("/chats", response_model=Page[Chat])
async def list_chats(staff: Staff, assistant: AssistantDep, page: PageQuery) -> Slice[Chat]:
    """The person's own chats, the one used last first."""
    return await assistant.chats(staff, page)


@router.delete("/chats/{chat_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_chat(chat_id: UUID, staff: Staff, assistant: AssistantDep) -> None:
    await assistant.delete_chat(staff, chat_id)
