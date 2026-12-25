from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse

from app.core.deps import SessionDep
from app.notifications import webhook

router = APIRouter(prefix="/webhooks/whatsapp", tags=["webhooks"])


@router.get("", dependencies=[Depends(webhook.subscriber)], response_class=PlainTextResponse)
async def confirm_subscription(
    challenge: Annotated[str, Query(alias="hub.challenge", pattern=r"^[0-9]{1,40}$")],
) -> str:
    return challenge


@router.post("", dependencies=[Depends(webhook.signed_by_meta)])
async def receive_event(request: Request, session: SessionDep) -> None:
    await webhook.receive(session, await request.body())
