"""What the page sends and gets. A card is only a suggestion: its button calls a normal route."""

import unicodedata
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, Field, PositiveInt, StringConstraints

from app.calls.selection import CallDay
from app.contacts.models import ContactKind
from app.core.imports import MAX_ROWS
from app.core.paging import PageRequest
from app.core.roles import StaffRole
from app.core.schemas import Schema, UtcDatetime
from app.core.search import SearchText
from app.core.text import JOINERS
from app.files.schemas import FileKind
from app.playbooks.schemas import SeenVersion
from app.playbooks.spec import PlaybookSpec
from app.runs.schemas import Audience, RunMessage

MAX_SUGGESTIONS = 4


class Screen(StrEnum):
    TODAY = "today"
    APPROVALS = "approvals"
    CALLS = "calls"
    ORDERS = "orders"
    CONTACTS = "contacts"
    PRODUCTS = "products"


class ExportKind(StrEnum):
    CALLS = "calls"
    CONTACTS = "contacts"
    RESULTS = "results"


class ReviewDecision(StrEnum):
    APPROVE = "approve"
    DECLINE = "decline"


class Filters(Schema):
    """Named as the lists name them. Only those that the screen or file has are filled."""

    date: CallDay | None = None
    playbook: UUID | None = None
    kind: ContactKind | None = None
    q: SearchText | None = None


class _Card(Schema):
    title: str
    """What the button will do, in one line, written by code from checked data."""


class PlaybookDraftCard(_Card):
    type: Literal["playbook_draft"] = "playbook_draft"
    spec: PlaybookSpec
    playbook_id: UUID | None
    based_on: SeenVersion | None
    """The version that was changed, to save with, so that a newer edit is never overwritten."""
    problems: list[str]


class PublishCard(SeenVersion, _Card):
    type: Literal["publish"] = "publish"
    playbook_id: UUID


class TestCallCard(_Card):
    __test__ = False  # Not a pytest class.

    type: Literal["test_call"] = "test_call"
    playbook_id: UUID
    version: PositiveInt


class CallPlanCard(_Card):
    type: Literal["call_plan"] = "call_plan"
    playbook_id: UUID
    audience: Audience
    message: RunMessage | None


class StopRunCard(_Card):
    type: Literal["stop_run"] = "stop_run"
    run_id: UUID


class UploadCard(_Card):
    type: Literal["upload"] = "upload"
    kind: FileKind


class ApprovalsCard(_Card):
    type: Literal["approvals"] = "approvals"
    proposal_ids: Annotated[list[UUID], Field(min_length=1)]
    decision: ReviewDecision


class StopContactingCard(_Card):
    type: Literal["stop_contacting"] = "stop_contacting"
    contact_ids: Annotated[list[UUID], Field(min_length=1)]


class InviteCard(_Card):
    type: Literal["invite"] = "invite"
    role: StaffRole


class OpenCard(_Card):
    type: Literal["open"] = "open"
    screen: Screen
    filters: Filters


class ExportCard(_Card):
    type: Literal["export"] = "export"
    kind: ExportKind
    filters: Filters


# A named type, so that the generated schema has it as `Card`.
type Card = Annotated[
    PlaybookDraftCard
    | PublishCard
    | TestCallCard
    | CallPlanCard
    | StopRunCard
    | UploadCard
    | ApprovalsCard
    | StopContactingCard
    | InviteCard
    | OpenCard
    | ExportCard,
    Field(discriminator="type"),
]
# Their routes refuse a manager, so a manager never gets them.
OWNER_CARDS = (
    PlaybookDraftCard,
    PublishCard,
    CallPlanCard,
    StopRunCard,
    UploadCard,
    InviteCard,
)

_LONGEST_NAME = 200


def _tidy(text: str) -> str:
    """A person cannot change what their file or a column is called, so nothing is refused."""
    return " ".join(_without_marks(" ".join(text.split())).split())[:_LONGEST_NAME]


def _without_marks(text: str, kept: str = JOINERS) -> str:
    return "".join(
        char for char in text if char in kept or not unicodedata.category(char).startswith("C")
    )


FileText = Annotated[str, AfterValidator(_tidy)]


class AttachedFile(Schema):
    """What `POST /files/read` found. The rows themselves stay in the page."""

    name: FileText
    kind: FileKind
    rows: Annotated[int, Field(ge=0, le=MAX_ROWS)]
    columns: Annotated[list[FileText], Field(max_length=50)]


def _visible(text: str) -> str:
    """Text copied from a chat app often carries invisible marks. They would only hide things."""
    seen = _without_marks(text.replace("\t", " "), f"\n{JOINERS}").strip()
    if not seen:
        raise ValueError("must not be empty")
    return seen


MessageText = Annotated[str, StringConstraints(max_length=2000), AfterValidator(_visible)]


class NewMessage(Schema):
    text: MessageText
    file: AttachedFile | None = None
    chat: UUID | None = None
    """The chat it goes on with. Without one, it starts a new chat."""


class MessageQuery(PageRequest):
    chat: UUID | None = None
    """One of the person's chats. Without it, the one used last."""


class AssistantReply(Schema):
    id: UUID
    chat_id: UUID
    text: str
    """Plain text. New lines matter."""
    cards: list[Card]
    suggestions: Annotated[list[str], Field(max_length=MAX_SUGGESTIONS)]
    """Short answers to put in the message box. They do nothing by themselves."""


class Step(StrEnum):
    """A part of the work on one message, named when it begins."""

    UNDERSTAND = "understand"
    LOOK_UP = "look_up"
    DRAFT = "draft"
    PREPARE = "prepare"
    WRITE = "write"


class Progress(Schema):
    steps: list[Step]
    """In the order they began, so the last one is under way. Empty when nothing is."""


class Chat(Schema):
    """One of a person's own chats, for the list of earlier ones."""

    id: UUID
    title: str
    """How it began."""
    last_at: UtcDatetime


class AssistantExchange(Schema):
    """One message and its reply."""

    id: UUID
    text: str
    file: AttachedFile | None
    reply: AssistantReply
    created_at: UtcDatetime
