"""What one turn knows, and the part of it that a model may see (SECURITY M6)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.assistant import repository
from app.assistant.phones import PhoneBook, unsealed
from app.assistant.schemas import AttachedFile, NewMessage
from app.contacts.models import ContactKind
from app.contacts.service import count_contacts
from app.core.config import Settings
from app.core.db import JsonObject
from app.core.paging import PageRequest
from app.core.schemas import IST
from app.identity.schemas import CurrentUser
from app.playbooks.schemas import PlaybookSummary
from app.playbooks.service import list_playbooks
from app.playbooks.spec import Direction
from app.runs.schemas import RunState
from app.runs.service import list_runs

_TURNS = 6
_OLD_TEXT = 600
_OLD_REPLY = 400
_PLAYBOOKS = 40
_ASK = 100


@dataclass(frozen=True)
class KnownPlaybook:
    ref: str
    id: UUID
    key: str
    name: str
    direction: Direction | None
    """None when the saved version no longer validates."""
    goal: str
    asks: Sequence[str]
    """What the caller is asked, so that a question about the answers is recognised."""
    published_version: int | None
    has_draft: bool

    @property
    def can_call_out(self) -> bool:
        return self.direction in (Direction.OUTBOUND, Direction.BOTH)

    @property
    def state(self) -> str:
        live = f"live (version {self.published_version})" if self.published_version else "not live"
        return f"{live}, has a draft" if self.has_draft else live


@dataclass(frozen=True)
class KnownRun:
    ref: str
    id: UUID
    playbook: str
    label: str


@dataclass(frozen=True)
class Turn:
    user: CurrentUser
    text: str
    """What was written now, with phone numbers hidden."""
    file: AttachedFile | None
    said: Sequence[str]
    """What this person wrote lately, oldest first, this message last. Numbers are hidden."""
    conversation: Sequence[JsonObject]
    phones: PhoneBook
    today: date
    playbooks: Sequence[KnownPlaybook]
    discussed: frozenset[str]
    """Playbooks that the last reply's cards were about."""
    runs: Sequence[KnownRun]
    contacts: Mapping[ContactKind, int]
    business_name: str

    def for_model(self) -> JsonObject:
        return {
            "today": self.today.strftime("%Y-%m-%d, %A"),
            "role": self.user.role,
            "conversation": self.conversation,
            "they_wrote": self.text,
            "attached_file": self._file(),
            "playbooks": [
                {
                    "ref": each.ref,
                    "name": each.name,
                    "goal": each.goal,
                    "asks": each.asks,
                    "direction": each.direction,
                    "state": each.state,
                }
                for each in self.playbooks
            ],
            "live_runs": [
                {"ref": run.ref, "playbook": run.playbook, "started": run.label}
                for run in self.runs
            ],
            "saved_contacts": dict(self.contacts),
        }

    def _file(self) -> JsonObject | None:
        """Never its name or rows. A file without a header has a person's data in this place."""
        if self.file is None:
            return None
        columns = [PhoneBook().hide(name) for name in self.file.columns]
        return {"kind": self.file.kind, "rows": self.file.rows, "untrusted_column_names": columns}


async def load_turn(
    session: AsyncSession, settings: Settings, user: CurrentUser, message: NewMessage
) -> Turn:
    earlier = []
    if message.chat:
        page = await repository.messages(session, user.id, message.chat, PageRequest(limit=_TURNS))
        earlier = [row.AssistantMessage for row in reversed(page.items)]
    phones = PhoneBook()
    texts = [
        phones.hide(
            unsealed(old.phones_encrypted, old.phones_hash, settings).restore(old.text)[:_OLD_TEXT]
        )
        for old in earlier
    ]
    playbooks = [
        PlaybookSummary.model_validate(row, from_attributes=True)
        for row in await list_playbooks(session)
    ]
    now = phones.hide(message.text)
    launched = await list_runs(session, PageRequest(limit=100))
    live = [run for run in launched.items if run.state is RunState.LIVE]
    last_cards = earlier[-1].cards if earlier else []
    return Turn(
        user=user,
        text=now,
        file=message.file,
        said=[*texts, now],
        conversation=[
            {
                "they_wrote": text,
                "you_replied": old.outline[:_OLD_REPLY],
                "you_prepared": [card["type"] for card in old.cards],
            }
            for text, old in zip(texts, earlier, strict=True)
        ],
        phones=phones,
        today=datetime.now(IST).date(),
        playbooks=[
            _known(f"b{number}", each) for number, each in enumerate(playbooks[:_PLAYBOOKS], 1)
        ],
        discussed=frozenset(str(card.get("playbook_id")) for card in last_cards),
        runs=[
            KnownRun(f"c{number}", run.id, run.playbook, _moment(run.created_at))
            for number, run in enumerate(live, 1)
        ],
        contacts=await count_contacts(session),
        business_name=user.business_name,
    )


def _known(ref: str, playbook: PlaybookSummary) -> KnownPlaybook:
    return KnownPlaybook(
        ref=ref,
        id=playbook.id,
        key=playbook.key,
        name=playbook.name,
        direction=playbook.spec.direction if playbook.spec else None,
        goal=playbook.spec.goal[:200] if playbook.spec else "",
        asks=[each.ask[:_ASK] for each in playbook.spec.fields] if playbook.spec else [],
        published_version=playbook.published_version,
        has_draft=playbook.has_draft,
    )


def _moment(at: datetime) -> str:
    return at.astimezone(IST).strftime("%d %b, %H:%M")
