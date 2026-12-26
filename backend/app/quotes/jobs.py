"""Makes a transcribed call searchable. If it fails, the call's results are complete anyway."""

from collections.abc import Mapping
from functools import partial
from uuid import UUID

from app.calls import repository as calls
from app.calls.jobs import EMBED
from app.calls.models import CallState
from app.core.deps import SessionFactory
from app.core.external import ExternalFailure
from app.core.logging import log_event
from app.jobs.runner import JobKind
from app.quotes import repository
from app.quotes.exchanges import exchanges, searchable
from app.quotes.models import IndexedExchange
from app.sarvam.chat import LanguageModels
from app.sarvam.usage import Purpose

_DOCUMENT_PREFIX = "title: none | text: "
DOCUMENT_VERSION = "index_exchange.v1"


def quote_jobs(sessions: SessionFactory, models: LanguageModels) -> Mapping[str, JobKind]:
    return {EMBED: JobKind(partial(embed, sessions, models), attempts=4, paid=True)}


async def embed(sessions: SessionFactory, models: LanguageModels, call_id: UUID) -> None:
    async with sessions() as session:
        call = await calls.call(session, call_id)
        if call is None or call.state is not CallState.COMPLETED:
            raise ExternalFailure("no_transcript")
        if await repository.is_indexed(session, call_id):
            return
        found = exchanges(await calls.transcript(session, call_id))
    if not found:
        return
    vectors = await models.embed(
        [_DOCUMENT_PREFIX + searchable(exchange) for exchange in found],
        Purpose(DOCUMENT_VERSION, call_id),
    )
    async with sessions() as session, session.begin():
        call = await calls.lock_call(session, call_id)
        if call is None or call.erased_at or await repository.is_indexed(session, call_id):
            return
        session.add_all(
            IndexedExchange(
                call_id=call_id,
                first_seq=exchange[0].seq,
                last_seq=exchange[-1].seq,
                embedding=vector,
                model=models.embedding_model,
            )
            for exchange, vector in zip(found, vectors, strict=True)
        )
    log_event("call.indexed", call_id=call_id, exchanges=len(found))
