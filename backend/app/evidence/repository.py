from collections import defaultdict
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Utterance
from app.evidence.models import FieldValue, ValueEvidence
from app.evidence.schemas import CapturedValue, Quote


async def captured_values(session: AsyncSession, call_id: UUID) -> list[CapturedValue]:
    """Every value from one call, with the words behind it."""
    evidence = (
        select(ValueEvidence.field_value_id, Utterance)
        .join(Utterance, Utterance.id == ValueEvidence.utterance_id)
        .where(ValueEvidence.call_id == call_id)
        .order_by(Utterance.seq)
    )
    quotes = defaultdict(list)
    for value_id, said in await session.execute(evidence):
        quotes[value_id].append(Quote(utterance_id=said.id, speaker=said.speaker, text=said.text))
    values = (
        select(FieldValue)
        .where(FieldValue.call_id == call_id)
        .order_by(FieldValue.field_key, FieldValue.item_index)
    )
    return [
        CapturedValue(
            field_key=value.field_key,
            item_index=value.item_index,
            status=value.status,
            value=value.value,
            quotes=quotes[value.id],
        )
        for value in await session.scalars(values)
    ]
