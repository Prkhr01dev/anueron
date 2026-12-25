from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import SessionDep
from app.identity.access import SignedIn
from app.results import service
from app.results.schemas import DailySummary, ResultFilter, ResultsPage, SummaryQuery

router = APIRouter(tags=["results"])


@router.get("/results")
async def list_results(
    user: SignedIn, session: SessionDep, query: Annotated[ResultFilter, Query()]
) -> ResultsPage:
    return await service.list_results(session, query, user.role)


@router.get("/summary")
async def daily_summary(
    user: SignedIn, session: SessionDep, query: Annotated[SummaryQuery, Query()]
) -> DailySummary:
    return await service.daily_summary(session, query, user.role)
