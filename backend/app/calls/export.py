from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.calls import repository
from app.calls.schemas import CallExport
from app.core.ids import new_id
from app.core.spreadsheets import Export, Link, words
from app.results.service import RESPONDENTS

_COLUMNS = (
    *("Contact", "Started (IST)", "Playbook", "Direction", "Source", "State"),
    *("Length in seconds", "Cost in rupees", "Call"),
)


async def export_calls(
    session: AsyncSession, query: CallExport, staff_id: UUID, app_origin: str
) -> Export:
    async with session.begin():
        found = await repository.calls_to_export(session, query)
        record(session, staff_id, "call.exported", new_id(), count=len(found.items))
    return Export(
        name="calls",
        about=f"{RESPONDENTS}. Calls from Anueron.",
        columns=_COLUMNS,
        rows=[
            (
                call.contact_name,
                call.started_at,
                call.playbook,
                words(call.direction),
                words(call.source),
                words(call.state),
                round((call.ended_at - call.started_at).total_seconds())
                if call.started_at and call.ended_at
                else None,
                None if call.cost_paise is None else call.cost_paise / 100,
                Link("Open the call", f"{app_origin}/calls/{call.id}"),
            )
            for call in found.items
        ],
        is_cut=found.next_before is not None,
    )
