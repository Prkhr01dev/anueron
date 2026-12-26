from uuid import UUID

from pydantic import BaseModel, ValidationError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls import incoming, outgoing
from app.core.config import Settings
from app.core.errors import Conflict, InvalidInput, describe_validation, found
from app.core.logging import log_event
from app.core.tenancy import acting_for
from app.core.transactions import begin_unique
from app.webhooks.models import WebhookEvent
from app.webhooks.nonce import ProvenDelivery
from app.webhooks.schemas import CallFinished, OutboundCallFinished


async def call_finished(session: AsyncSession, settings: Settings, body: bytes) -> None:
    """Refusing a call nothing answers leaves the delivery failed at Sarvam, to be sent again."""
    call = _read(CallFinished, body).finished()
    business_id = await incoming.business_of(session, settings, call)
    with acting_for(found(business_id, incoming.NO_PLAYBOOK)):
        async with session.begin():
            call_id = await incoming.record_call(session, settings, call)
            await _remember(session, call.interaction_id, found(call_id, incoming.NO_PLAYBOOK))


async def outbound_call_finished(session: AsyncSession, delivery: ProvenDelivery) -> None:
    outcome = _read(OutboundCallFinished, delivery.body).outcome()
    if outcome is None:
        log_event("call.outcome_unclear", call_id=delivery.call_id)
        return
    # Two calls cannot share one conversation, so such a delivery is refused.
    async with begin_unique(session, Conflict("Another call has this interaction.")):
        await outgoing.record_outcome(session, delivery.call_id, outcome)
        await _remember(session, f"outbound/{delivery.call_id}", delivery.call_id)


def _read[Event: BaseModel](kind: type[Event], body: bytes) -> Event:
    try:
        return kind.model_validate_json(body)
    except ValidationError as error:
        raise InvalidInput(describe_validation(error.errors())) from None


async def _remember(session: AsyncSession, event_key: str, call_id: UUID) -> None:
    delivery = insert(WebhookEvent).values(event_key=event_key, call_id=call_id)
    await session.execute(delivery.on_conflict_do_nothing())
