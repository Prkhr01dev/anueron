from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response, status

from app.contacts import export, service
from app.contacts.schemas import (
    ContactExport,
    ContactFilter,
    ContactRow,
    ContactSummary,
    NewName,
)
from app.core.csv_import import CsvBody, read_csv
from app.core.deps import SessionDep, SettingsDep
from app.core.imports import ImportReport, RowsToImport, check_given
from app.core.paging import AnyRow, Page, Slice
from app.core.spreadsheets import XLSX_RESPONSE, download
from app.identity.access import Owner, Staff

router = APIRouter(prefix="/contacts", tags=["contacts"])


@router.get("", response_model=Page[ContactSummary])
async def list_contacts(
    _: Staff, session: SessionDep, query: Annotated[ContactFilter, Query()]
) -> Slice[AnyRow]:
    return await service.list_contacts(session, query)


@router.get("/export.xlsx", response_class=Response, responses=XLSX_RESPONSE)
async def export_contacts(
    staff: Staff, session: SessionDep, query: Annotated[ContactExport, Query()]
) -> Response:
    return await download(await export.export_contacts(session, query, staff.id))


@router.post("/import")
async def import_contacts(
    owner: Owner,
    body: CsvBody,
    session: SessionDep,
    settings: SettingsDep,
    dry_run: bool = False,
) -> ImportReport:
    sheet = read_csv(body, ContactRow)
    return await service.import_contacts(session, settings, sheet, owner.id, dry_run=dry_run)


@router.post("/import/rows")
async def import_contact_rows(
    owner: Owner,
    sent: RowsToImport,
    session: SessionDep,
    settings: SettingsDep,
    dry_run: bool = False,
) -> ImportReport:
    sheet = check_given(sent, ContactRow)
    return await service.import_contacts(session, settings, sheet, owner.id, dry_run=dry_run)


@router.put("/{contact_id}/name", response_model=ContactSummary)
async def set_name(contact_id: UUID, wanted: NewName, staff: Staff, session: SessionDep) -> AnyRow:
    return await service.set_name(session, contact_id, wanted, staff.id)


@router.post("/{contact_id}/suppress", status_code=status.HTTP_204_NO_CONTENT)
async def suppress_contact(contact_id: UUID, staff: Staff, session: SessionDep) -> None:
    await service.suppress_contact(session, contact_id, staff.id)
