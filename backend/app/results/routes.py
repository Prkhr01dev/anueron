from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.core.deps import SessionDep, SettingsDep
from app.core.spreadsheets import XLSX_RESPONSE, download
from app.identity.access import SignedIn, Staff
from app.results import export, service
from app.results.schemas import DailySummary, ResultExport, ResultFilter, ResultsPage, SummaryQuery

router = APIRouter(tags=["results"])


@router.get("/results")
async def list_results(
    user: SignedIn, session: SessionDep, query: Annotated[ResultFilter, Query()]
) -> ResultsPage:
    return await service.list_results(session, query, user.role)


# Demo visitors stay out until the public demo exists (FR-14): a file cannot be taken back.
@router.get("/results/export.xlsx", response_class=Response, responses=XLSX_RESPONSE)
async def export_results(
    staff: Staff,
    session: SessionDep,
    settings: SettingsDep,
    query: Annotated[ResultExport, Query()],
) -> Response:
    return await download(
        await export.export_results(session, query, staff.id, staff.role, settings.app_origin)
    )


@router.get("/summary")
async def daily_summary(
    user: SignedIn, session: SessionDep, query: Annotated[SummaryQuery, Query()]
) -> DailySummary:
    return await service.daily_summary(session, query, user.role)
