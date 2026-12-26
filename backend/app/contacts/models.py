from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import CheckConstraint, ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, Entity, enum_type

# HMAC-SHA256 is 32 bytes, so a plaintext number cannot be stored by mistake.
PHONE_HASH_IS_HMAC = "octet_length(phone_hash) = 32"


class ContactKind(StrEnum):
    NEW = "new"  # an unknown caller nobody has classified yet
    SHOP = "shop"
    DEALER = "dealer"
    CUSTOMER = "customer"
    OWNER = "owner"  # receives confirmations, with the same consent rules as everyone else


class ConsentPurpose(StrEnum):
    AI_CALL = "ai_call"
    PUBLIC_DEMO = "public_demo"
    WHATSAPP = "whatsapp"


class Contact(Entity, Base):
    __tablename__ = "contacts"
    __table_args__ = (
        UniqueConstraint("business_id", "phone_hash"),
        CheckConstraint(PHONE_HASH_IS_HMAC, name="phone_hash_length"),
        # AES-GCM output is a 12-byte nonce, the ciphertext and a 16-byte tag.
        CheckConstraint("octet_length(phone_encrypted) > 28", name="phone_encrypted_length"),
        CheckConstraint("phone_last4 ~ '^[0-9]{4}$'", name="phone_last4_digits"),
    )

    kind: Mapped[ContactKind] = mapped_column(enum_type(ContactKind))
    name: Mapped[str | None]
    language: Mapped[str | None]
    phone_encrypted: Mapped[bytes]
    # Its own index too: before a phone rings, the gate looks for calls of every business.
    phone_hash: Mapped[bytes] = mapped_column(index=True)
    phone_last4: Mapped[str]


class Consent(Entity, Base):
    __tablename__ = "consents"
    __table_args__ = (
        Index(
            "uq_consents_one_active",
            "contact_id",
            "purpose",
            unique=True,
            postgresql_where=text("withdrawn_at IS NULL"),
        ),
        CheckConstraint("withdrawn_at >= granted_at", name="withdrawn_after_granted"),
    )

    contact_id: Mapped[UUID] = mapped_column(ForeignKey("contacts.id"), index=True)
    purpose: Mapped[ConsentPurpose] = mapped_column(enum_type(ConsentPurpose))
    method: Mapped[str]
    granted_at: Mapped[datetime]
    withdrawn_at: Mapped[datetime | None]


class Suppression(Entity, Base):
    """Keyed by phone hash, not contact, because it must outlive a deleted contact.

    It protects the person from every business here, so all of them can read it. It names nobody.
    """

    __tablename__ = "suppressions"
    __table_args__ = (
        UniqueConstraint("business_id", "phone_hash"),
        CheckConstraint(PHONE_HASH_IS_HMAC, name="phone_hash_length"),
    )

    # Its own index too, because the question is asked across businesses.
    phone_hash: Mapped[bytes] = mapped_column(index=True)
    method: Mapped[str]
