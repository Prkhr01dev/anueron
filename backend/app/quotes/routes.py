from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import SessionFactoryDep
from app.core.external import ExternalFailure
from app.core.limits import LimitsDep
from app.identity.access import Staff
from app.quotes import service
from app.quotes.schemas import FoundQuotes, QuoteQuery
from app.sarvam.causes import unavailable
from app.sarvam.deps import LanguageModelsDep

router = APIRouter(prefix="/quotes", tags=["quotes"])
_WHAT_NOW = "Nothing was changed. Try again in a minute."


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
        raise unavailable(failure, "this search", _WHAT_NOW) from failure
    return FoundQuotes(items=found)
