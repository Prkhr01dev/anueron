from uuid import UUID

from fastapi import APIRouter, status

from app.core.deps import SessionDep, SettingsDep
from app.core.paging import Page, PageQuery, Slice
from app.identity.access import Owner, Staff
from app.runs import service
from app.runs.schemas import NewRun, PersonInRun, RunPlan, RunPreview, RunSummary

router = APIRouter(prefix="/runs", tags=["runs"])


@router.post("/preview")
async def preview_run(
    plan: RunPlan, _: Owner, session: SessionDep, settings: SettingsDep
) -> RunPreview:
    return await service.preview(session, settings, plan)


@router.post("", status_code=status.HTTP_201_CREATED)
async def launch_run(
    new_run: NewRun, owner: Owner, session: SessionDep, settings: SettingsDep
) -> RunSummary:
    return await service.launch(session, settings, new_run, owner.id)


@router.get("", response_model=Page[RunSummary])
async def list_runs(_: Staff, session: SessionDep, page: PageQuery) -> Slice[RunSummary]:
    return await service.list_runs(session, page)


@router.get("/{run_id}")
async def get_run(run_id: UUID, _: Staff, session: SessionDep) -> RunSummary:
    return await service.get_run(session, run_id)


@router.get("/{run_id}/people", response_model=Page[PersonInRun])
async def list_people(
    run_id: UUID, _: Staff, session: SessionDep, page: PageQuery
) -> Slice[PersonInRun]:
    return await service.list_people(session, run_id, page)


# A manager may stop what only an owner may launch: stopping is always the safe side.
@router.post("/{run_id}/stop", status_code=status.HTTP_204_NO_CONTENT)
async def stop_run(run_id: UUID, staff: Staff, session: SessionDep) -> None:
    await service.stop(session, run_id, staff.id)
