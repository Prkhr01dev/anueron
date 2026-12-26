"""Sessions: signing in and out, and changing a password."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.core.errors import InvalidInput, Unauthenticated
from app.core.ids import new_id
from app.core.tenancy import acting_for, business_with
from app.identity import repository
from app.identity.credentials import digest, hash_new_password, new_token, password_matches
from app.identity.models import Business, Session, User
from app.identity.schemas import Credentials, CurrentUser, PasswordChange

SESSION_LIFETIME = timedelta(hours=12)


async def log_in(session: AsyncSession, credentials: Credentials) -> str:
    refusal = Unauthenticated("Email or password is incorrect.")
    business_id = await business_with(session, User.email, credentials.email)
    # An unknown email goes the same way as a known one, so it also takes as long.
    with acting_for(business_id or new_id()):
        async with session.begin():
            user = await repository.active_user_by_email(session, credentials.email)
        checked_hash = user.password_hash if user else None
        if not await password_matches(checked_hash, credentials.password) or user is None:
            raise refusal
        async with session.begin():
            if not await _unchanged_since(session, user.id, checked_hash):
                raise refusal
            return open_session(session, user.id)


def open_session(session: AsyncSession, user_id: UUID) -> str:
    token = new_token()
    expires_at = datetime.now(UTC) + SESSION_LIFETIME
    session.add(Session(token_hash=digest(token), user_id=user_id, expires_at=expires_at))
    return token


async def log_out(session: AsyncSession, token: str) -> None:
    async with session.begin():
        await repository.delete_session(session, digest(token))


async def log_out_everywhere(session: AsyncSession, user_id: UUID) -> None:
    async with session.begin():
        await repository.delete_sessions_of(session, user_id)
        record(session, user_id, "user.signed_out_everywhere", user_id)


async def user_for_token(session: AsyncSession, token: str) -> tuple[User, Business] | None:
    business_id = await business_with(session, Session.token_hash, digest(token))
    if business_id is None:
        return None
    with acting_for(business_id):
        async with session.begin():
            user = await repository.user_by_token(session, digest(token))
            return (user, await repository.business(session)) if user else None


async def change_password(
    session: AsyncSession, user: CurrentUser, token: str, change: PasswordChange
) -> None:
    refusal = InvalidInput("The current password is incorrect.")
    async with session.begin():
        account = await repository.active_user_by_email(session, user.email)
    checked_hash = account.password_hash if account else None
    if not await password_matches(checked_hash, change.current_password):
        raise refusal
    new_hash = await hash_new_password(change.new_password, user.email)
    async with session.begin():
        account = await _unchanged_since(session, user.id, checked_hash)
        if account is None:
            raise refusal
        account.password_hash = new_hash
        await repository.delete_sessions_of(session, user.id, keep=digest(token))
        await repository.delete_reset_of(session, user.id)
        record(session, user.id, "user.password_changed", user.id)


async def change_name(session: AsyncSession, user_id: UUID, name: str | None) -> None:
    async with session.begin():
        user = await repository.lock_user(session, user_id)
        if user is None or user.name == name:
            return
        user.name = name
        record(session, user_id, "user.name_changed", user_id)


async def _unchanged_since(
    session: AsyncSession, user_id: UUID, checked_hash: str | None
) -> User | None:
    """Hashing takes a while and holds no lock, so the account may have changed meanwhile."""
    user = await repository.lock_user(session, user_id)
    return user if user and user.is_active and user.password_hash == checked_hash else None
