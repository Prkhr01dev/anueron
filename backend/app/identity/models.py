from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Entity, enum_type
from app.core.roles import Role


class User(Entity, Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lower_case"),)

    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role: Mapped[Role] = mapped_column(enum_type(Role))
    is_active: Mapped[bool] = mapped_column(default=True)


class Session(Entity, Base):
    __tablename__ = "sessions"

    token_hash: Mapped[bytes] = mapped_column(unique=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[datetime]


class Invitation(Entity, Base):
    """Open until accepted or revoked. An expired one stays open, so replace it by revoking it."""

    __tablename__ = "invitations"
    __table_args__ = (
        Index(
            "uq_invitations_one_open",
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
