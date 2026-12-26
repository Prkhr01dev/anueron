from fastapi import APIRouter, status

from app.core.deps import SessionDep, SettingsDep
from app.webhooks import service
from app.webhooks.nonce import OurDelivery
from app.webhooks.signature import SignedBody

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/sarvam/calls", status_code=status.HTTP_204_NO_CONTENT)
async def sarvam_call_finished(
    body: SignedBody, session: SessionDep, settings: SettingsDep
) -> None:
    await service.call_finished(session, settings, body)


@router.post("/sarvam/outbound-calls", status_code=status.HTTP_204_NO_CONTENT)
async def sarvam_outbound_call_finished(delivery: OurDelivery, session: SessionDep) -> None:
    await service.outbound_call_finished(session, delivery)
