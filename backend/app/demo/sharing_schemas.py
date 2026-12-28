from enum import StrEnum
from typing import Literal

from app.contacts.schemas import ConsentDay, ContactText
from app.core.schemas import Schema


class CannotShare(StrEnum):
    NO_DEMO = "no_demo"
    """This business is not the one that the public demo shows."""
    ERASED = "erased"
    NO_CONTACT = "no_contact"
    """Nobody is on record who could agree."""
    NOT_FINISHED = "not_finished"
    MAY_NAME_AN_ADDRESS = "may_name_an_address"


class Sharing(Schema):
    is_shared: bool
    why_not: CannotShare | None
    has_agreed: bool
    """Whether the person's agreement to a public demo is saved already."""


class Agreement(Schema):
    agreed_on: ConsentDay
    method: ContactText


class ShareCall(Schema):
    has_listened: Literal[True]
    """An owner heard the whole call and nobody is named in it, which no program can tell."""
    agreement: Agreement | None = None
    """Needed when none is saved yet."""
