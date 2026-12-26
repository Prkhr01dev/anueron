"""Finds what people said about something, by meaning (Architecture 7)."""

from app.core.deps import SessionFactory
from app.core.roles import Role
from app.evidence.phones import mask_lines, without_phone_numbers
from app.quotes import repository
from app.quotes.schemas import FoundQuote, QuoteQuery
from app.sarvam.chat import LanguageModels
from app.sarvam.usage import Purpose

# What Sarvam's docs ask for in front of a search. The version is saved with the cost.
_QUERY_PREFIX = "task: search result | query: "
QUERY_VERSION = "search_quotes.v1"


async def search_quotes(
    sessions: SessionFactory,
    models: LanguageModels,
    query: QuoteQuery,
    role: Role,
    *,
    for_model: bool = False,
) -> list[FoundQuote]:
    """Up to 8 exchanges with their utterance IDs, nearest first.

    The server sets `role`, never the model that asks (SECURITY M2). Use `for_model` when a model
    will read the answer: phone numbers are then hidden, as they always are for demo visitors.
    Raises `ExternalFailure` when Sarvam does not answer or the spend cap is reached.
    """
    text = _QUERY_PREFIX + without_phone_numbers(query.q)
    [vector] = await models.embed([text], Purpose(QUERY_VERSION))
    async with sessions() as session:
        rows = await repository.nearest(session, query, vector, models.embedding_model, role)
        lines = await repository.lines_of(session, [row.id for row in rows])
    found = [
        FoundQuote(
            call_id=row.call_id,
            playbook=row.playbook,
            started_at=row.started_at,
            lines=lines[row.id],
            similarity=row.similarity,
        )
        for row in rows
    ]
    return [_masked(quote) for quote in found] if for_model or role is Role.DEMO else found


def _masked(found: FoundQuote) -> FoundQuote:
    texts = mask_lines([line.text for line in found.lines])
    return found.model_copy(
        update={
            "lines": [
                line.model_copy(update={"text": text})
                for line, text in zip(found.lines, texts, strict=True)
            ]
        }
    )
