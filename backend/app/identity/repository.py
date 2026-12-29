from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import ColumnElement, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.paging import AnyRow, CountedSlice, PageRequest, paginate_counted
from app.core.roles import Role
from app.identity.models import Business, Invitation, PasswordReset, Plan, Session, User

# How the team sees one of its own. Nobody has to give a name.
shown_name = func.coalesce(User.name, User.email)


async def business(session: AsyncSession) -> Business:
    """The one in force: its policy hides all others."""
    return (await session.scalars(select(Business))).one()


async def may_reach_people(session: AsyncSession) -> bool:
    return (await business(session)).may_reach_people


async def change_business(
    session: AsyncSession, business_id: UUID, **values: Plan | bool | int | None
) -> bool:
    """Only as the operator. False when there is no such business."""
    statement = update(Business).where(Business.id == business_id)
    changed = statement.values(**values).returning(Business.id)
    return await session.scalar(changed) is not None


async def is_business(session: AsyncSession, business_id: UUID) -> bool:
    """Across businesses."""
    known = select(Business.id).where(Business.id == business_id)
    return await session.scalar(known) is not None


async def only_business(session: AsyncSession) -> UUID | None:
    """Across businesses. Where there is just one, leaving it out is not a doubt."""
    ids = (await session.scalars(select(Business.id).limit(2))).all()
    return ids[0] if len(ids) == 1 else None


async def business_ids(session: AsyncSession) -> Sequence[UUID]:
    """Across businesses."""
    return (await session.scalars(select(Business.id).order_by(Business.id))).all()


async def businesses(session: AsyncSession) -> Sequence[Business]:
    """Only as the operator."""
    return (await session.scalars(select(Business).order_by(Business.id))).all()


async def active_user_by_email(session: AsyncSession, email: str) -> User | None:
    return await session.scalar(select(User).where(User.email == email, User.is_active))


async def lock_active_user_by_email(session: AsyncSession, email: str) -> User | None:
    statement = select(User).where(User.email == email, User.is_active).with_for_update()
    return await session.scalar(statement)


async def email_is_taken(session: AsyncSession, email: str) -> bool:
    return bool(await session.scalar(select(select(User).where(User.email == email).exists())))


async def users(session: AsyncSession, page: PageRequest) -> CountedSlice[AnyRow]:
    statement = select(User.id, User.email, User.role, User.name, User.is_active)
    return await paginate_counted(session, statement, User.id, page)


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


async def user_by_reset(session: AsyncSession, token_hash: bytes) -> User | None:
    return await session.scalar(
        select(User)
        .join(PasswordReset, PasswordReset.user_id == User.id)
        .where(
            PasswordReset.token_hash == token_hash,
            PasswordReset.expires_at > func.now(),
            User.is_active,
        )
    )


async def delete_reset_of(session: AsyncSession, user_id: UUID) -> None:
    await session.execute(delete(PasswordReset).where(PasswordReset.user_id == user_id))


def _is_open() -> ColumnElement[bool]:
    return Invitation.accepted_at.is_(None) & Invitation.revoked_at.is_(None)


async def open_invitations(session: AsyncSession, page: PageRequest) -> CountedSlice[AnyRow]:
    """Expired ones too, so the owner can see who never signed up."""
    statement = select(
        Invitation.id, Invitation.email, Invitation.role, Invitation.expires_at
    ).where(_is_open())
    return await paginate_counted(session, statement, Invitation.id, page)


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
