"""Who has an account in a business. An invitation is the only way to join one."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.core.errors import Conflict, Forbidden, InvalidInput, NotFound, found
from app.core.ids import new_id
from app.core.paging import AnyRow, CountedSlice, PageRequest
from app.core.quotas import require_room
from app.core.roles import Role
from app.core.tenancy import acting_for, business_with
from app.core.transactions import add_first, begin_unique
from app.identity import repository
from app.identity.credentials import digest, hash_new_password, new_token
from app.identity.models import Invitation, User
from app.identity.schemas import IssuedInvitation, NewInvitation, SignUp, UserChange
from app.identity.service import open_session

INVITATION_LIFETIME = timedelta(hours=48)


async def invite(
    session: AsyncSession, app_origin: str, new: NewInvitation, invited_by: UUID | None
) -> IssuedInvitation:
    """An account in another business stays unknown here: only its own holder is told."""
    token = new_token()
    invitation = Invitation(
        id=new_id(),
        email=new.email,
        role=Role(new.role),
        token_hash=digest(token),
        invited_by=invited_by,
        expires_at=datetime.now(UTC) + INVITATION_LIFETIME,
    )
    async with begin_unique(session, Conflict("Someone else just invited this email.")):
        if invited_by is not None:
            await _lock_owners(session, invited_by)
        if await repository.email_is_taken(session, new.email):
            raise Conflict("This email already has an account.")
        await require_room(session, Invitation)
        await repository.revoke_open_invitations(session, Invitation.email == new.email)
        session.add(invitation)
        record(session, invited_by, "invitation.created", invitation.id, role=new.role)
    return IssuedInvitation(
        id=invitation.id,
        email=invitation.email,
        role=invitation.role,
        expires_at=invitation.expires_at,
        # Browsers never send a fragment, so the token stays out of logs and Referer headers.
        link=f"{app_origin}/sign-up#token={token}",
    )


async def list_invitations(session: AsyncSession, page: PageRequest) -> CountedSlice[AnyRow]:
    return await repository.open_invitations(session, page)


async def revoke_invitation(session: AsyncSession, invitation_id: UUID, owner_id: UUID) -> None:
    async with session.begin():
        if not await repository.revoke_open_invitations(session, Invitation.id == invitation_id):
            raise NotFound("Invitation not found.")
        record(session, owner_id, "invitation.revoked", invitation_id)


async def sign_up(session: AsyncSession, request: SignUp) -> str:
    """Creates the invited account and returns a session token for it."""
    refusal = InvalidInput("This invitation link does not work. Ask the owner for a new one.")
    # The invitation is locked, so only the email can turn out to be in use.
    taken = Conflict("This email already has an account, so it cannot join this business.")
    token_hash = digest(request.token.get_secret_value())
    business_id = await business_with(session, Invitation.token_hash, token_hash)
    if business_id is None:
        raise refusal
    with acting_for(business_id):
        async with session.begin():
            invitation = await repository.lock_usable_invitation(session, token_hash)
        if invitation is None:
            raise refusal
        password_hash = await hash_new_password(request.password, invitation.email)
        async with begin_unique(session, taken):
            invitation = await repository.lock_usable_invitation(session, token_hash)
            if invitation is None:
                raise refusal
            return await _accept(session, invitation, password_hash)


async def _accept(session: AsyncSession, invitation: Invitation, password_hash: str) -> str:
    invitation.accepted_at = datetime.now(UTC)
    user = User(
        id=new_id(),
        email=invitation.email,
        password_hash=password_hash,
        role=invitation.role,
    )
    await add_first(session, user)
    record(session, user.id, "user.signed_up", user.id, invitation_id=str(invitation.id))
    return open_session(session, user.id)


async def _lock_owners(session: AsyncSession, acting: UUID) -> Sequence[User]:
    """An owner removed while their request was waiting must not grant access to anyone."""
    owners = await repository.lock_active_owners(session)
    if acting not in [owner.id for owner in owners]:
        raise Forbidden("Your role does not allow this. Ask an owner to do it.")
    return owners


async def list_users(session: AsyncSession, page: PageRequest) -> CountedSlice[AnyRow]:
    return await repository.users(session, page)


async def change_user(
    session: AsyncSession, user_id: UUID, change: UserChange, owner_id: UUID
) -> User:
    async with session.begin():
        owners = await _lock_owners(session, owner_id)
        user = found(await repository.lock_user(session, user_id), "User")
        role = Role(change.role) if change.role else user.role
        is_active = user.is_active if change.is_active is None else change.is_active
        if (role, is_active) == (user.role, user.is_active):
            return user
        if [owner.id for owner in owners] == [user.id]:
            raise Conflict("This is the last active owner. Make someone else an owner first.")
        user.role, user.is_active = role, is_active
        await repository.delete_sessions_of(session, user_id)
        await repository.delete_reset_of(session, user_id)
        # Otherwise a removed owner could come back through a link they made beforehand.
        await repository.revoke_open_invitations(session, Invitation.invited_by == user_id)
        record(session, owner_id, "user.changed", user_id, role=role, is_active=is_active)
    return user
