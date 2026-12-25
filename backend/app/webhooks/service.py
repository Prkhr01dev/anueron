from pydantic import ValidationError
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls import incoming
from app.core.config import Settings
from app.core.errors import InvalidInput, describe_validation, found
from app.webhooks.models import WebhookEvent
from app.webhooks.schemas import CallFinished


async def call_finished(session: AsyncSession, settings: Settings, body: bytes) -> None:
    """Refusing a call nothing answers leaves the delivery failed at Sarvam, to be sent again."""
    try:
        event = CallFinished.model_validate_json(body)
    except ValidationError as error:
        raise InvalidInput(describe_validation(error.errors())) from None
    async with session.begin():
        call_id = found(
            await incoming.record_call(session, settings, event.finished()),
            "Playbook for this number",
        )
        delivery = insert(WebhookEvent).values(event_key=event.interaction_id, call_id=call_id)
        await session.execute(delivery.on_conflict_do_nothing())
