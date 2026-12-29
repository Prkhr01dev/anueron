from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, FetchedValue, ForeignKey, Index, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Entity, enum_type
from app.core.ids import new_id
from app.core.roles import Role


class Plan(StrEnum):
    FREE = "free"  # a few calls in the browser, once
    FULL = "full"


class Business(Base):
    """Owns every other row. Its policy compares its own ID, so nobody sees another's name."""

    __tablename__ = "businesses"
    __table_args__ = (
        CheckConstraint("btrim(name) <> ''", name="name_not_blank"),
        CheckConstraint("spend_cap_paise >= 0", name="spend_cap_not_negative"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=new_id)
    name: Mapped[str]
    # Only the operator's role can set it. Triggers need it before a phone line answers, a phone
    # is dialled or a message leaves.
    may_reach_people: Mapped[bool] = mapped_column(server_default=text("false"))
    # Only the operator's role can change it.
    plan: Mapped[Plan] = mapped_column(enum_type(Plan), server_default=text("'free'"))
    # Only the operator's role can change it. It can lower the cap that all businesses have, never
    # raise it, and on the free plan it takes the place of the number of calls.
    # Left out of an INSERT, as whoever signs up has no right to set it.
    spend_cap_paise: Mapped[int | None] = mapped_column(server_default=FetchedValue())
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class User(Entity, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("email = lower(email)", name="email_lower_case"),
        CheckConstraint("btrim(name) <> ''", name="name_not_blank"),
    )

    # Unique across businesses: signing in has nothing else to tell people apart.
    email: Mapped[str] = mapped_column(unique=True)
    # What the person wants to be called. Nothing checks it, so it never says who someone is.
    name: Mapped[str | None]
    password_hash: Mapped[str]
    role: Mapped[Role] = mapped_column(enum_type(Role))
    is_active: Mapped[bool] = mapped_column(default=True)


class Session(Entity, Base):
    __tablename__ = "sessions"

    token_hash: Mapped[bytes] = mapped_column(unique=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[datetime]


class PasswordReset(Entity, Base):
    """The one link of a person who forgot their password. Deleted once used or replaced."""

    __tablename__ = "password_resets"
    __table_args__ = (
        # SHA-256 is 32 bytes, so the token itself cannot be stored by mistake.
        CheckConstraint("octet_length(token_hash) = 32", name="token_hash_length"),
    )

    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    token_hash: Mapped[bytes] = mapped_column(unique=True)
    expires_at: Mapped[datetime]


class Invitation(Entity, Base):
    """Open until accepted or revoked. An expired one stays open, so replace it by revoking it."""

    __tablename__ = "invitations"
    __table_args__ = (
        Index(
            "uq_invitations_one_open",
            "business_id",
            "email",
            unique=True,
            postgresql_where=text("accepted_at IS NULL AND revoked_at IS NULL"),
        ),
        CheckConstraint("email = lower(email)", name="email_lower_case"),
        CheckConstraint("role <> 'demo'", name="role_is_staff"),
        # SHA-256 is 32 bytes, so the token itself cannot be stored by mistake.
        CheckConstraint("octet_length(token_hash) = 32", name="token_hash_length"),
        CheckConstraint("num_nonnulls(accepted_at, revoked_at) <= 1", name="one_outcome"),
    )

    email: Mapped[str]
    role: Mapped[Role] = mapped_column(enum_type(Role))
    token_hash: Mapped[bytes] = mapped_column(unique=True)
    # Null when invited from the command line.
    invited_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[datetime]
    accepted_at: Mapped[datetime | None]
    revoked_at: Mapped[datetime | None]
