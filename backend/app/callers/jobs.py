"""Finds what a caller without a saved name called themselves and their shop (FR-4).

The model only points at a line and copies a name from it. The code keeps the name if the caller
said it there, word for word, so the agent's words and guesses never name anyone.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, StringConstraints
from sqlalchemy import exists, select

from app.callers.models import Named, SaidName
from app.calls import repository as calls
from app.calls.jobs import FIND_NAME
from app.calls.models import CallState, Speaker, Utterance
from app.contacts.models import Contact
from app.core.deps import SessionFactory
from app.core.external import ExternalFailure
from app.core.logging import log_event
from app.core.prompts import Prompt, read_prompt
from app.core.schemas import IST
from app.core.text import tidy
from app.evidence.checks import quote_matches
from app.evidence.extraction import call_data, line_ids
from app.jobs.runner import JobKind
from app.sarvam.chat import LanguageModels
from app.sarvam.strict import StrictShape
from app.sarvam.usage import Purpose


class _Said(StrictShape):
    # Asked for first. A model that must say whose name it is stops handing over other people's.
    whose: Literal["their_own", "someone_else", "told_to_write", "nobody"]
    line: Annotated[str, StringConstraints(pattern=r"^(u\d{1,6})?$")]
    # On one line, because `quote_matches` looks for each line of a quote by itself.
    name: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=80), AfterValidator(tidy)
    ]


class _Answer(StrictShape):
    person: _Said
    shop: _Said


@dataclass(frozen=True)
class CallerJobs:
    sessions: SessionFactory
    models: LanguageModels
    prompt: Prompt = field(default_factory=lambda: read_prompt("find_name.v1"))

    @property
    def kinds(self) -> Mapping[str, JobKind]:
        return {FIND_NAME: JobKind(self.find, attempts=4, paid=True)}

    async def find(self, call_id: UUID) -> None:
        async with self.sessions() as session:
            call = await calls.call(session, call_id)
            if call is None or call.state is not CallState.COMPLETED:
                raise ExternalFailure("no_transcript")
            contact = await session.get(Contact, call.contact_id) if call.contact_id else None
            if call.erased_at or (contact and contact.name):
                return
            lines = await calls.transcript(session, call_id)
        if not any(line.speaker is Speaker.CONTACT for line in lines):
            return
        called_on = (call.started_at or call.created_at).astimezone(IST).date()
        answer = await self.models.write_json(
            _Answer,
            self.prompt.text,
            call_data(lines, called_on),
            Purpose(self.prompt.version, call_id),
        )
        names = _checked(call_id, answer, lines)
        async with self.sessions() as session, session.begin():
            saved = await calls.lock_call(session, call_id)
            is_named = select(exists().where(SaidName.call_id == call_id))
            if saved is None or saved.erased_at or await session.scalar(is_named):
                return
            session.add_all(names)
        log_event("call.names", call_id=call_id, found=len(names))


def _checked(call_id: UUID, answer: _Answer, lines: Sequence[Utterance]) -> list[SaidName]:
    """A name that the caller did not say in that line is left out.

    The model often gives a shop's name, or its first word, as the person's too. The shop's says it.
    """
    ids = line_ids(lines)
    spoken = {line.id: line.text for line in lines if line.speaker is Speaker.CONTACT}
    names = []
    is_shop = quote_matches(answer.person.name, answer.shop.name)
    for kind, said in ((Named.PERSON, answer.person), (Named.SHOP, answer.shop)):
        line = ids.get(said.line)
        if kind is Named.PERSON and is_shop:
            continue
        if said.whose == "their_own" and line in spoken and quote_matches(said.name, spoken[line]):
            names.append(SaidName(call_id=call_id, kind=kind, utterance_id=line, name=said.name))
    return names
