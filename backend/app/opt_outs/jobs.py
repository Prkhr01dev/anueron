"""Finds "do not call me again" in a transcript and stops the number (SECURITY C5).

The model only points at lines. Which number is stopped comes from the call's own record, so
nothing that is said in a call can stop somebody else's, and nothing said can allow one again.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Annotated
from uuid import UUID

from pydantic import Field

from app.calls import repository as calls
from app.calls.jobs import FIND_OPT_OUT
from app.calls.models import CallState, OptOut, Speaker, Utterance
from app.contacts.service import suppress_caller
from app.core.deps import SessionFactory
from app.core.external import ExternalFailure, TryAgainLater
from app.core.logging import log_event
from app.core.prompts import Prompt, read_prompt
from app.core.schemas import IST
from app.evidence.checks import quote_matches
from app.evidence.extraction import Cited, call_data, line_ids, quotes_in
from app.jobs.runner import JobKind
from app.opt_outs.models import OptOutLine
from app.opt_outs.schemas import OptOutEffect
from app.opt_outs.service import effect_of
from app.sarvam.chat import LanguageModels
from app.sarvam.strict import StrictShape
from app.sarvam.usage import Purpose


class _Answer(StrictShape):
    lines: Annotated[list[Cited], Field(max_length=20)]
    is_clear: bool


@dataclass(frozen=True)
class OptOutJobs:
    sessions: SessionFactory
    models: LanguageModels
    prompt: Prompt = field(default_factory=lambda: read_prompt("find_opt_out.v1"))

    @property
    def kinds(self) -> Mapping[str, JobKind]:
        """Over two hours of attempts: once they end, the person cannot be called any more."""
        return {FIND_OPT_OUT: JobKind(self.find, attempts=8, paid=True)}

    async def find(self, call_id: UUID) -> None:
        async with self.sessions() as session:
            call = await calls.call(session, call_id)
            if call is None or call.state is not CallState.COMPLETED:
                raise ExternalFailure("no_transcript")
            if call.opt_out or call.erased_at:
                return
            lines = await calls.transcript(session, call_id)
        called_on = (call.started_at or call.created_at).astimezone(IST).date()
        opt_out, quotes = OptOut.NONE, dict[UUID, str]()
        if any(line.speaker is Speaker.CONTACT for line in lines):
            answer = await self.models.write_json(
                _Answer,
                self.prompt.text,
                call_data(lines, called_on),
                Purpose(self.prompt.version, call_id),
            )
            opt_out, quotes = _checked(answer, lines)
        await self._save(call_id, opt_out, quotes)

    async def _save(self, call_id: UUID, opt_out: OptOut, quotes: Mapping[UUID, str]) -> None:
        """The answer and the stop in one commit. The gate waits for the first and needs both."""
        async with self.sessions() as session, session.begin():
            call = await calls.lock_call(session, call_id)
            if call is None or call.opt_out or call.erased_at:
                return
            call.opt_out = opt_out
            session.add_all(
                OptOutLine(call_id=call_id, utterance_id=line, quote=quote)
                for line, quote in quotes.items()
            )
            if (
                opt_out is not OptOut.NONE
                and call.contact_id
                and effect_of(call) is OptOutEffect.STOPPED
            ):
                await suppress_caller(session, call.contact_id, call_id)
        log_event("call.opt_out", call_id=call_id, result=opt_out)


def _checked(answer: _Answer, lines: Sequence[Utterance]) -> tuple[OptOut, dict[UUID, str]]:
    """In doubt the person is left alone: a wrong call cannot be taken back."""
    quotes, all_real = quotes_in(answer.lines, line_ids(lines))
    if not all_real:
        raise TryAgainLater("model_bad_answer")
    cited = [line for line in lines if line.id in quotes]
    if not any(line.speaker is Speaker.CONTACT for line in cited):
        return OptOut.NONE, {}
    is_certain = answer.is_clear and all(
        quote_matches(quotes[line.id], line.text) for line in cited
    )
    return OptOut.ASKED if is_certain else OptOut.UNSURE, quotes
