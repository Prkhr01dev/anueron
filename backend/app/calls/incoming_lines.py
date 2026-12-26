"""Which playbook answers which of our numbers. An owner decides."""

from collections.abc import Sequence
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.calls import incoming_repository as repository
from app.calls.incoming import inbound_version
from app.calls.incoming_schemas import LineAssignment
from app.core.config import Settings
from app.core.errors import Conflict, found
from app.core.paging import AnyRow
from app.core.phone import seal_phone
from app.identity.businesses import require_permission_to_reach_people


async def list_lines(session: AsyncSession) -> Sequence[AnyRow]:
    return await repository.lines(session)


async def assign_line(
    session: AsyncSession, settings: Settings, line: LineAssignment, owner_id: UUID
) -> None:
    async with session.begin():
        if await inbound_version(session, line.playbook_id, datetime.now(UTC)) is None:
            raise Conflict("Only a published playbook for incoming calls can answer a number.")
        await require_permission_to_reach_people(session)
        phone = seal_phone(line.phone, settings)
        line_id = await repository.save_line(session, phone, line.playbook_id)
        if line_id is None:
            raise Conflict("This number already answers for another business.")
        record(session, owner_id, "phone_line.assigned", line_id, playbook_id=str(line.playbook_id))


async def remove_line(session: AsyncSession, line_id: UUID, owner_id: UUID) -> None:
    async with session.begin():
        found(await repository.remove_line(session, line_id), "Phone line")
        record(session, owner_id, "phone_line.removed", line_id)
