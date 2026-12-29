"""Opening a business, and what the operator of this deployment lets one do."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.core.errors import Conflict, Forbidden, NotFound
from app.core.ids import new_id
from app.core.roles import Role
from app.core.tenancy import acting_for, as_operator
from app.core.transactions import add_first, begin_unique
from app.identity import repository
from app.identity.credentials import hash_new_password
from app.identity.models import Business, Plan, User
from app.identity.schemas import CurrentUser, NewBusiness
from app.identity.service import open_session


async def sign_up(session: AsyncSession, request: NewBusiness) -> tuple[str, CurrentUser]:
    """Creates a business with its first owner, and a session for them. Returns its token too.

    The refusal does tell that an email is in use. Without a way to send mail, success and refusal
    cannot look alike, so a limit per address slows down whoever tries a list of emails.
    """
    refusal = Conflict("This email cannot be used to sign up. If you have an account, sign in.")
    password_hash = await hash_new_password(request.password, request.email)
    business = Business(id=new_id(), name=request.business_name)
    owner = User(id=new_id(), email=request.email, password_hash=password_hash, role=Role.OWNER)
    with acting_for(business.id):
        async with begin_unique(session, refusal):
            await add_first(session, business)
            await add_first(session, owner)
            record(session, owner.id, "business.signed_up", business.id)
            token = open_session(session, owner.id)
    user = CurrentUser(
        id=owner.id,
        email=owner.email,
        name=None,
        role=owner.role,
        business_name=business.name,
    )
    return token, user


async def rename(session: AsyncSession, name: str, owner_id: UUID) -> None:
    """How the app shows it. What callers hear stays in each playbook."""
    async with session.begin():
        business = await repository.business(session)
        if business.name == name:
            return
        business.name = name
        # Without the name: the log is kept for longer than some data (SECURITY D3).
        record(session, owner_id, "business.renamed", business.id)


async def add_business(session: AsyncSession, name: str) -> UUID:
    """For the operator, who vouches for it: it may call without limits and reach people."""
    business = Business(id=new_id(), name=name)
    with acting_for(business.id):
        async with session.begin():
            await add_first(session, business)
            record(session, None, "business.added", business.id)
    await allow_reaching_people(session, business.id, allowed=True)
    await set_plan(session, business.id, Plan.FULL)
    return business.id


async def allow_reaching_people(session: AsyncSession, business_id: UUID, *, allowed: bool) -> None:
    """Phone lines, phone calls to people and WhatsApp messages. Off for whoever signs up."""
    with acting_for(business_id):
        async with session.begin():
            async with as_operator(session):
                is_known = await repository.change_business(
                    session, business_id, may_reach_people=allowed
                )
            if not is_known:
                raise NotFound("Business not found.")
            record(session, None, "business.reach_changed", business_id, allowed=allowed)


async def set_plan(session: AsyncSession, business_id: UUID, plan: Plan) -> None:
    """For the operator. A business that signs up by itself has only the free calls."""
    with acting_for(business_id):
        async with session.begin():
            async with as_operator(session):
                is_known = await repository.change_business(session, business_id, plan=plan)
            if not is_known:
                raise NotFound("Business not found.")
            record(session, None, "business.plan_changed", business_id, plan=plan)


async def set_spend_cap(session: AsyncSession, business_id: UUID, paise: int | None) -> None:
    """For the operator. Counts everything the business has ever spent. None takes it away."""
    with acting_for(business_id):
        async with session.begin():
            async with as_operator(session):
                is_known = await repository.change_business(
                    session, business_id, spend_cap_paise=paise
                )
            if not is_known:
                raise NotFound("Business not found.")
            record(session, None, "business.spend_cap_changed", business_id, paise=paise)


async def require_permission_to_reach_people(session: AsyncSession) -> None:
    if not await repository.may_reach_people(session):
        raise Forbidden(
            "Phone lines and messages are not switched on for your business yet."
            " Ask whoever runs this service to allow them."
        )
