"""Proof that a delivery about an outgoing call came from Sarvam (SECURITY W1).

Instant calls are not signed. Each carries a secret of its own, which Sarvam sends back.
"""

from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from pydantic import ValidationError

from app.calls.models import Call
from app.calls.outgoing import knows_nonce
from app.core.deps import SessionFactoryDep
from app.core.errors import Unauthenticated
from app.core.tenancy import acting_for, business_with
from app.identity.access import access_rule
from app.webhooks.schemas import OutboundProof


@dataclass(frozen=True)
class ProvenDelivery:
    call_id: UUID
    body: bytes


@access_rule
async def with_our_nonce(
    request: Request, sessions: SessionFactoryDep
) -> AsyncIterator[ProvenDelivery]:
    """Every failure gives the same answer, so a stranger learns nothing about our calls.

    The rest of the request works for the business that made the call.
    """
    refused = Unauthenticated("This delivery does not belong to a call we made.")
    body = await request.body()
    try:
        ours = OutboundProof.model_validate_json(body).webhook_config.metadata
    except ValidationError:
        raise refused from None
    async with sessions() as session:
        business_id = await business_with(session, Call.id, ours.call_id)
    if business_id is None:
        raise refused
    with acting_for(business_id):
        async with sessions() as session:
            if not await knows_nonce(session, ours.call_id, ours.nonce):
                raise refused
        yield ProvenDelivery(ours.call_id, body)


OurDelivery = Annotated[ProvenDelivery, Depends(with_our_nonce)]
