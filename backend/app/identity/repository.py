from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import ColumnElement, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.roles import Role
from app.identity.models import Invitation, Session, User


async def active_user_by_email(session: AsyncSession, email: str) -> User | None:
    return await session.scalar(select(User).where(User.email == email, User.is_active))


async def email_is_taken(session: AsyncSession, email: str) -> bool:
    return bool(await session.scalar(select(select(User).where(User.email == email).exists())))


async def users(session: AsyncSession) -> Sequence[User]:
    return (await session.scalars(select(User).order_by(User.email))).all()


async def lock_user(session: AsyncSession, user_id: UUID) -> User | None:
    """Reads the row again: a user loaded before the lock may be out of date."""
    return await session.get(User, user_id, with_for_update=True, populate_existing=True)


async def lock_active_owners(session: AsyncSession) -> Sequence[User]:
    """A fixed order, so two requests queue instead of deadlocking."""
    statement = (
        select(User)
        .where(User.role == Role.OWNER, User.is_active)
        .order_by(User.id)
        .with_for_update()
    )
    return (await session.scalars(statement)).all()


async def user_by_token(session: AsyncSession, token_hash: bytes) -> User | None:
    return await session.scalar(
        select(User)
        .join(Session, Session.user_id == User.id)
        .where(Session.token_hash == token_hash, Session.expires_at > func.now(), User.is_active)
    )


async def delete_session(session: AsyncSession, token_hash: bytes) -> None:
    await session.execute(delete(Session).where(Session.token_hash == token_hash))


async def delete_sessions_of(
    session: AsyncSession, user_id: UUID, *, keep: bytes | None = None
) -> None:
    statement = delete(Session).where(Session.user_id == user_id)
    if keep is not None:
        statement = statement.where(Session.token_hash != keep)
    await session.execute(statement)


def _is_open() -> ColumnElement[bool]:
    return Invitation.accepted_at.is_(None) & Invitation.revoked_at.is_(None)


async def open_invitations(session: AsyncSession) -> Sequence[Invitation]:
    """Expired ones too, so the owner can see who never signed up."""
    statement = select(Invitation).where(_is_open()).order_by(Invitation.id.desc())
    return (await session.scalars(statement)).all()


async def lock_usable_invitation(session: AsyncSession, token_hash: bytes) -> Invitation | None:
    return await session.scalar(
        select(Invitation)
        .where(Invitation.token_hash == token_hash, _is_open(), Invitation.expires_at > func.now())
        .with_for_update()
        .execution_options(populate_existing=True)
    )


async def revoke_open_invitations(
    session: AsyncSession, condition: ColumnElement[bool]
) -> Sequence[UUID]:
    statement = (
        update(Invitation)
        .where(_is_open(), condition)
        .values(revoked_at=func.now())
        .returning(Invitation.id)
    )
    return (await session.scalars(statement)).all()
