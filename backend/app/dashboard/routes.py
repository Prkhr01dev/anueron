from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import SessionDep, SettingsDep
from app.dashboard import service
from app.dashboard.schemas import (
    Attention,
    CallFigures,
    DashboardQuery,
    FindingFigures,
    PeopleFigures,
    ProductFigures,
    QualityFigures,
    UnusedPeriod,
)
from app.identity.access import Staff

router = APIRouter(prefix="/analytics", tags=["dashboard"])

Chosen = Annotated[DashboardQuery, Query()]


@router.get("")
async def get_calls(_: Staff, session: SessionDep, query: Chosen) -> CallFigures:
    return await service.call_figures(session, query)


@router.get("/attention")
async def get_attention(
    _: Staff, session: SessionDep, __: Annotated[UnusedPeriod, Query()]
) -> Attention:
    return await service.attention(session)


@router.get("/products")
async def get_products(_: Staff, session: SessionDep, query: Chosen) -> ProductFigures:
    return await service.product_figures(session, query)


@router.get("/findings")
async def get_findings(user: Staff, session: SessionDep, query: Chosen) -> FindingFigures:
    return await service.finding_figures(session, query, user.role)


@router.get("/people")
async def get_people(_: Staff, session: SessionDep, query: Chosen) -> PeopleFigures:
    return await service.people_figures(session, query)


@router.get("/quality")
async def get_quality(
    user: Staff, session: SessionDep, settings: SettingsDep, query: Chosen
) -> QualityFigures:
    return await service.quality_figures(session, query, user.role, settings)
