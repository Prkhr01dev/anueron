"""How a call gets into the public demo: an owner listened, and the person agreed to it."""

from datetime import datetime, time
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.calls.repository import lock_call
from app.contacts.models import Consent, ConsentPurpose
from app.core.errors import Conflict, InvalidInput, found
from app.core.paging import AnyRow
from app.core.schemas import IST
from app.demo import repository
from app.demo.sharing_schemas import Agreement, CannotShare, ShareCall, Sharing
from app.privacy.repository import lock_contact


async def read_sharing(session: AsyncSession, call_id: UUID, *, has_demo: bool) -> Sharing:
    call = found(await repository.shareable(session, call_id), "Call")
    return Sharing(
        is_shared=call.is_public_demo and call.has_agreed,
        why_not=_why_not(call, has_demo=has_demo),
        has_agreed=call.has_agreed,
    )


async def share(
    session: AsyncSession, call_id: UUID, wanted: ShareCall, owner_id: UUID, *, has_demo: bool
) -> None:
    """Repeating it changes nothing."""
    async with session.begin():
        call = found(await lock_call(session, call_id), "Call")
        if call.contact_id:
            # Two calls of one person can be shared at once, and only one agreement may be saved.
            await lock_contact(session, call.contact_id)
        facts = found(await repository.shareable(session, call_id), "Call")
        if _why_not(facts, has_demo=has_demo) or call.contact_id is None:
            raise Conflict("This call cannot be shown in the public demo.")
        if facts.is_public_demo and facts.has_agreed:
            return
        if not facts.has_agreed:
            if wanted.agreement is None:
                raise InvalidInput("Say when and how the person agreed to a public demo.")
            session.add(_consent(call.contact_id, wanted.agreement))
        call.is_public_demo = True
        record(session, owner_id, "call.shared", call_id)


async def stop_sharing(session: AsyncSession, call_id: UUID, owner_id: UUID) -> None:
    async with session.begin():
        call = found(await lock_call(session, call_id), "Call")
        if not call.is_public_demo:
            return
        call.is_public_demo = False
        await session.flush()
        if call.contact_id:
            await lock_contact(session, call.contact_id)
            await repository.withdraw_unused_agreement(session, call.contact_id)
        record(session, owner_id, "call.unshared", call_id)


def _why_not(call: AnyRow, *, has_demo: bool) -> CannotShare | None:
    if not has_demo:
        return CannotShare.NO_DEMO
    if call.is_erased:
        return CannotShare.ERASED
    if call.contact_id is None:
        return CannotShare.NO_CONTACT
    if not call.is_finished:
        return CannotShare.NOT_FINISHED
    if call.may_name_an_address:
        return CannotShare.MAY_NAME_AN_ADDRESS
    return None


def _consent(contact_id: UUID, agreement: Agreement) -> Consent:
    return Consent(
        contact_id=contact_id,
        purpose=ConsentPurpose.PUBLIC_DEMO,
        method=agreement.method,
        granted_at=datetime.combine(agreement.agreed_on, time(), IST),
    )
