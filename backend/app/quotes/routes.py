from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import SessionFactoryDep
from app.core.errors import Unavailable
from app.core.external import ExternalFailure
from app.core.limits import LimitsDep
from app.identity.access import Staff
from app.quotes import service
from app.quotes.schemas import FoundQuotes, QuoteQuery
from app.sarvam.deps import LanguageModelsDep

router = APIRouter(prefix="/quotes", tags=["quotes"])


@router.get("")
async def search_quotes(
    staff: Staff,
    sessions: SessionFactoryDep,
    models: LanguageModelsDep,
    limits: LimitsDep,
    query: Annotated[QuoteQuery, Query()],
) -> FoundQuotes:
    limits.quote_search_by_user.hit(str(staff.id))
    try:
        found = await service.search_quotes(sessions, models, query, staff.role)
    except ExternalFailure as failure:
        raise Unavailable.because(failure) from failure
    return FoundQuotes(items=found)
