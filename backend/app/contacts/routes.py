from uuid import UUID

from fastapi import APIRouter, status

from app.contacts import service
from app.contacts.schemas import ContactSummary
from app.core.csv_import import CsvBody, ImportReport
from app.core.deps import SessionDep, SettingsDep
from app.core.paging import AnyRow, Page, PageQuery, Slice
from app.identity.access import Owner, Staff

router = APIRouter(prefix="/contacts", tags=["contacts"])


@router.get("", response_model=Page[ContactSummary])
async def list_contacts(_: Staff, session: SessionDep, page: PageQuery) -> Slice[AnyRow]:
    return await service.list_contacts(session, page)


@router.post("/import")
async def import_contacts(
    owner: Owner,
    body: CsvBody,
    session: SessionDep,
    settings: SettingsDep,
    dry_run: bool = False,
) -> ImportReport:
    return await service.import_contacts(session, settings, body, owner.id, dry_run=dry_run)


@router.post("/{contact_id}/suppress", status_code=status.HTTP_204_NO_CONTENT)
async def suppress_contact(contact_id: UUID, staff: Staff, session: SessionDep) -> None:
    await service.suppress_contact(session, contact_id, staff.id)
