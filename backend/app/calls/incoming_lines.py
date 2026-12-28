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
from app.core.tenancy import across_businesses
from app.identity.businesses import require_permission_to_reach_people


async def list_lines(session: AsyncSession) -> Sequence[AnyRow]:
    return await repository.lines(session)


async def assign_line(
    session: AsyncSession, settings: Settings, line: LineAssignment, owner_id: UUID
) -> None:
    async with session.begin():
        await _require_answering(session, line.playbook_id)
        await require_permission_to_reach_people(session)
        phone = seal_phone(line.phone, settings)
        if await repository.is_manager(session, phone.hash):
            raise Conflict("This is the number of a person who takes calls, so it stays theirs.")
        line_id = await repository.save_line(session, phone, line.playbook_id)
        if line_id is None:
            raise Conflict("This number already answers for another business.")
        record(session, owner_id, "phone_line.assigned", line_id, playbook_id=str(line.playbook_id))


async def set_playbook(
    session: AsyncSession, line_id: UUID, playbook_id: UUID, owner_id: UUID
) -> None:
    """Without the number, which staff never see: typing it again could connect another line."""
    async with session.begin():
        await _require_answering(session, playbook_id)
        await require_permission_to_reach_people(session)
        found(await repository.set_playbook(session, line_id, playbook_id), "Phone line")
        record(session, owner_id, "phone_line.assigned", line_id, playbook_id=str(playbook_id))


async def _require_answering(session: AsyncSession, playbook_id: UUID) -> None:
    if await inbound_version(session, playbook_id, datetime.now(UTC)) is None:
        raise Conflict("Only a published playbook for incoming calls can answer a number.")


async def set_manager(
    session: AsyncSession, settings: Settings, line_id: UUID, number: str | None, owner_id: UUID
) -> None:
    """Whose phone rings when a caller asks for a person."""
    phone = seal_phone(number, settings) if number else None
    if phone:
        # Another agent would answer, and the two would talk until the credits are gone.
        async with session.begin(), across_businesses(session):
            is_line = await repository.business_of_line(session, phone.hash) is not None
        if is_line:
            raise Conflict("The AI answers this number. Give the number of a person.")
    async with session.begin():
        await require_permission_to_reach_people(session)
        found(await repository.set_manager(session, line_id, phone), "Phone line")
        # Without the number: the log is kept for longer than some data (SECURITY D3).
        record(session, owner_id, "phone_line.manager_changed", line_id, is_set=phone is not None)


async def remove_line(session: AsyncSession, line_id: UUID, owner_id: UUID) -> None:
    async with session.begin():
        found(await repository.remove_line(session, line_id), "Phone line")
        record(session, owner_id, "phone_line.removed", line_id)
