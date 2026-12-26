"""A new password for someone who forgot theirs, through a link that the operator hands over.

Every change to a link happens while its user is locked, so using, replacing and withdrawing one
cannot overlap.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.core.errors import Conflict, InvalidInput, NotFound
from app.core.tenancy import acting_for, business_with
from app.identity import repository
from app.identity.credentials import digest, hash_new_password, new_token
from app.identity.models import PasswordReset, User
from app.identity.schemas import NewPasswordByLink
from app.identity.service import open_session

RESET_LIFETIME = timedelta(hours=1)


async def create_reset_link(session: AsyncSession, app_origin: str, email: str) -> str:
    """Only for the command line: whoever holds the link can take over the account."""
    business_id = await business_with(session, User.email, email)
    if business_id is None:
        raise NotFound("No account has this email.")
    token = new_token()
    with acting_for(business_id):
        async with session.begin():
            user = await repository.lock_active_user_by_email(session, email)
            if user is None:
                raise Conflict("This account is deactivated. An owner can activate it in the app.")
            await repository.delete_reset_of(session, user.id)
            session.add(
                PasswordReset(
                    user_id=user.id,
                    token_hash=digest(token),
                    expires_at=datetime.now(UTC) + RESET_LIFETIME,
                )
            )
            record(session, None, "user.password_reset_link_created", user.id)
    # Browsers never send a fragment, so the token stays out of logs and Referer headers.
    return f"{app_origin}/reset-password#token={token}"


async def reset_password(session: AsyncSession, request: NewPasswordByLink) -> str:
    """Ends every session of the person and returns the token of a new one."""
    refusal = InvalidInput(
        "This link does not work. It may be used, replaced or older than an hour."
        " Ask whoever runs this service for a new one."
    )
    token_hash = digest(request.token.get_secret_value())
    business_id = await business_with(session, PasswordReset.token_hash, token_hash)
    if business_id is None:
        raise refusal
    with acting_for(business_id):
        async with session.begin():
            user = await repository.user_by_reset(session, token_hash)
        if user is None:
            raise refusal
        password_hash = await hash_new_password(request.password, user.email)
        async with session.begin():
            await repository.lock_user(session, user.id)
            # Hashing takes a while and holds no lock, so the link may be gone by now.
            if await repository.user_by_reset(session, token_hash) is None:
                raise refusal
            user.password_hash = password_hash
            await repository.delete_reset_of(session, user.id)
            await repository.delete_sessions_of(session, user.id)
            record(session, user.id, "user.password_reset", user.id)
            return open_session(session, user.id)
