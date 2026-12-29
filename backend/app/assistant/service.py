"""The conversation: one message at a time for each person, saved with its reply or not at all."""

import asyncio
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from uuid import UUID

from pydantic import TypeAdapter, ValidationError

from app.actions.registry import ActionRegistry
from app.assistant import repository
from app.assistant.context import Turn
from app.assistant.lookups import read_only
from app.assistant.models import AssistantMessage
from app.assistant.phones import PhoneBook, unsealed
from app.assistant.pipeline import Pipeline
from app.assistant.plans import Outcome
from app.assistant.schemas import (
    OWNER_CARDS,
    AssistantExchange,
    AssistantReply,
    AttachedFile,
    Card,
    Chat,
    MessageQuery,
    NewMessage,
    Progress,
    Step,
)
from app.calls.spending import Cap
from app.core.config import Settings
from app.core.deps import SessionFactory
from app.core.errors import Conflict, NotFound, Unavailable, found
from app.core.external import ExternalFailure, OutOfCredits
from app.core.ids import new_id
from app.core.logging import log_event
from app.core.paging import PageRequest, Slice
from app.core.prompts import read_prompt
from app.core.roles import Role
from app.core.text import change_text
from app.identity.schemas import CurrentUser
from app.playbooks.drafting import Drafter
from app.sarvam.chat import LanguageModels

SECONDS = 30
_CARD: TypeAdapter[Card] = TypeAdapter(Card)


TITLE_LENGTH = 80


class Assistant:
    """Built once at startup. Without `models` it still shows and clears old messages."""

    def __init__(
        self,
        sessions: SessionFactory,
        settings: Settings,
        actions: ActionRegistry,
        templates: Mapping[str, str],
        models: LanguageModels | None,
    ) -> None:
        self._sessions = sessions
        self._settings = settings
        self._pipeline: Pipeline | None = None
        if models:
            drafter = Drafter(models, actions, templates, read_prompt("draft_playbook.v4"))
            self._pipeline = Pipeline(settings, actions, models, read_only(sessions), drafter)
        # In memory, which is enough while the API is one process.
        self._busy: dict[UUID, list[Step]] = {}

    async def send(self, user: CurrentUser, message: NewMessage) -> AssistantReply:
        """After any error nothing is saved, so the page keeps the text and can send it again."""
        if self._pipeline is None:
            raise Unavailable("The assistant needs the SARVAM settings listed in .env.example.")
        with self._only_one(user.id) as steps:
            chat_id = await self._chat(user.id, message.chat)
            try:
                async with asyncio.timeout(SECONDS):
                    turn, outcome = await self._pipeline.answer(user, message, steps.append)
            except TimeoutError:
                raise Unavailable(
                    f"The AI took longer than {SECONDS} seconds, so it was stopped. {_WHAT_NOW}"
                ) from None
            except ExternalFailure as failure:
                log_event("assistant.failed", user_id=user.id, error=failure.code)
                raise _unavailable(failure) from None
            row = self._row(user.id, message, turn, outcome)
            row.chat_id = chat_id
            async with self._sessions() as session, session.begin():
                session.add(row)
        cards = ",".join(card.type for card in outcome.cards) or "none"
        log_event("assistant.replied", message_id=row.id, cards=cards)
        return self._shown(row, user.role).reply

    def progress(self, user: CurrentUser) -> Progress:
        return Progress(steps=self._busy.get(user.id, []))

    async def _chat(self, user_id: UUID, asked: UUID | None) -> UUID:
        if asked is None:
            return new_id()
        async with self._sessions() as session:
            known = await repository.has_chat(session, user_id, asked)
        return found(asked if known else None, "Chat")

    async def history(self, user: CurrentUser, query: MessageQuery) -> Slice[AssistantExchange]:
        async with self._sessions() as session:
            chat_id = query.chat or await repository.newest_chat(session, user.id)
            if chat_id is None:
                return Slice([], None)
            saved = await repository.messages(session, user.id, chat_id, query)
        shown = [self._shown(row.AssistantMessage, user.role) for row in saved.items]
        return Slice(shown, saved.next_before)

    async def chats(self, user: CurrentUser, page: PageRequest) -> Slice[Chat]:
        async with self._sessions() as session:
            saved = await repository.chats(session, user.id, page)
        shown = [
            Chat(
                id=row.chat_id,
                title=unsealed(row.phones_encrypted, row.phones_hash, self._settings)
                .restore(row.text)
                .strip()[:TITLE_LENGTH],
                last_at=row.last_at,
            )
            for row in saved.items
        ]
        return Slice(shown, saved.next_before)

    async def delete_chat(self, user: CurrentUser, chat_id: UUID) -> None:
        with self._only_one(user.id):
            async with self._sessions() as session, session.begin():
                if not await repository.delete_chat(session, user.id, chat_id):
                    raise NotFound("Chat not found.")

    @contextmanager
    def _only_one(self, user_id: UUID) -> Iterator[list[Step]]:
        """A second message at once would be answered without the first, and paid for twice."""
        if user_id in self._busy:
            raise Conflict("The assistant is still answering your last message. Wait for it.")
        steps = self._busy[user_id] = []
        try:
            yield steps
        finally:
            del self._busy[user_id]

    def _row(
        self, user_id: UUID, message: NewMessage, turn: Turn, outcome: Outcome
    ) -> AssistantMessage:
        """Phone numbers are sealed apart, and a token takes the place of each one."""
        book = PhoneBook()
        text = book.hide(message.text)
        # A plan can hold a number from an earlier message, so those are sealed here too.
        book.numbers += [each for each in turn.phones.numbers if each not in book.numbers]
        sealed = book.seal(self._settings)
        return AssistantMessage(
            id=new_id(),
            user_id=user_id,
            text=text,
            file=message.file.model_dump(mode="json") if message.file else None,
            reply=book.swap(turn.phones.restore(outcome.text)),
            outline=outcome.outline,
            cards=[
                change_text(card.model_dump(mode="json", by_alias=True), book.swap)
                for card in outcome.cards
            ],
            suggestions=list(outcome.suggestions),
            phones_encrypted=[each.encrypted for each in sealed],
            phones_hash=[each.hash for each in sealed],
            prompt_version=" ".join(outcome.prompts),
        )

    def _shown(self, row: AssistantMessage, role: Role) -> AssistantExchange:
        phones = unsealed(row.phones_encrypted, row.phones_hash, self._settings)
        cards = [_card(change_text(each, phones.restore), role) for each in row.cards]
        return AssistantExchange(
            id=row.id,
            text=phones.restore(row.text),
            file=AttachedFile.model_validate(row.file) if row.file else None,
            reply=AssistantReply(
                id=row.id,
                chat_id=row.chat_id,
                text=phones.restore(row.reply),
                cards=[card for card in cards if card],
                suggestions=[phones.restore(text) for text in row.suggestions],
            ),
            created_at=row.created_at,
        )


def _card(saved: object, role: Role) -> Card | None:
    """None when it no longer validates, or is not for this role: a role can change later."""
    try:
        card = _CARD.validate_python(saved)
    except ValidationError:
        return None
    return None if isinstance(card, OWNER_CARDS) and role is not Role.OWNER else card


_INCOMPLETE = "Sarvam's AI model started an answer but did not finish it."
_NOT_REACHED = "Sarvam's AI service did not respond."
_FAILING = "Sarvam's AI service has a problem right now."
_REFUSED = (
    "Sarvam refused this server's request. If it happens again, tell whoever runs this service."
)
_UNKNOWN_CAUSE = "Something went wrong while the AI was answering."
_CAUSES = {
    "model_answer_cut": _INCOMPLETE,
    "model_did_not_answer": "Sarvam's AI model gave no answer to this message.",
    "model_bad_answer": "Sarvam's AI model gave an answer that could not be used.",
    "sarvam_bad_reply": "Sarvam's AI model gave an answer that could not be used.",
    "sarvam_timeout": _NOT_REACHED,
    "sarvam_unreachable": _NOT_REACHED,
    "sarvam_429": "Sarvam's AI service is getting too many requests. Wait a minute.",
    "sarvam_500": _FAILING,
    "sarvam_502": _FAILING,
    "sarvam_503": _FAILING,
    "sarvam_401": _REFUSED,
    "sarvam_403": _REFUSED,
}
_WHAT_NOW = "Nothing was saved, and your message is still here. Send it again."


def _unavailable(failure: ExternalFailure) -> Unavailable:
    if failure.code == Cap.DAILY:
        return Unavailable(
            "Today's spending limit is reached, so the assistant is paused until tomorrow."
            " Everything else keeps working."
        )
    if failure.code in set(Cap):
        return Unavailable(
            "The spending limit for AI is reached, so the assistant is paused. Everything else"
            " keeps working."
        )
    if isinstance(failure, OutOfCredits):
        return Unavailable("The Sarvam account has no credits left, so the assistant is paused.")
    return Unavailable(f"{_CAUSES.get(failure.code, _UNKNOWN_CAUSE)} {_WHAT_NOW}")
