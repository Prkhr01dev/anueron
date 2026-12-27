"""The only code that makes a phone ring.

A call is asked for at most once. It is saved as `dialing` before the request leaves, so whatever
happens after that, nothing here will ever dial it again (SECURITY C2, C6).
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls import repository as calls
from app.calls.messages import agent_variables, room_for_stock
from app.calls.models import Call, CallSource, CallState, NotCalled
from app.calls.recording import MAX_RECORDING_MS
from app.calls.spending import cap_passed
from app.commerce.briefing import stock_note
from app.core.config import OutboundLine, Settings
from app.core.deps import SessionFactory
from app.core.external import ExternalFailure, NotYet, OutOfCredits, UnclearResult
from app.core.logging import log_event
from app.core.paging import AnyRow
from app.core.phone import open_phone
from app.core.tenancy import across_businesses
from app.identity.credentials import digest, new_token
from app.identity.repository import may_reach_people
from app.jobs.runner import JobKind
from app.playbooks.disclosure import spoken_opening
from app.playbooks.spec import PlaybookSpec
from app.runs import repository
from app.runs.gate import EarlierCall, Line, Wait, may_dial, phone_problem
from app.runs.people import facts
from app.runs.service import PLACE_CALL
from app.sarvam.agents import PhoneCall, VoiceAgents

OUTCOME_PATH = "/api/v1/webhooks/sarvam/outbound-calls"
# A dialling this old has ended, even if we have not heard how.
_LONGEST_CALL = timedelta(milliseconds=MAX_RECORDING_MS)


def _now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class Dialer:
    sessions: SessionFactory
    agents: VoiceAgents
    settings: Settings
    clock: Callable[[], datetime] = field(default=_now)

    @property
    def kinds(self) -> Mapping[str, JobKind]:
        """One attempt: a worker that stopped half way must not start again."""
        return {PLACE_CALL: JobKind(self.place_call, attempts=1, paid=True)}

    async def place_call(self, call_id: UUID) -> None:
        async with self.sessions() as session, session.begin():
            dialled = await self._begin(session, call_id)
        if dialled is None:
            return
        try:
            attempt_id = await self.agents.place_call(*dialled)
        except UnclearResult as failure:
            await self._close(call_id, None)
            log_event("call.dial_unknown", call_id=call_id, error=failure.code)
        except OutOfCredits:
            await self._close(call_id, NotCalled.OUT_OF_CREDITS)
            raise  # Pauses the other paid jobs. This one then finds its call cancelled.
        except ExternalFailure as failure:
            await self._close(call_id, NotCalled.REFUSED_BY_PROVIDER)
            log_event("call.refused", call_id=call_id, error=failure.code)
        else:
            async with self.sessions() as session, session.begin():
                await calls.update_call(session, call_id, provider_attempt_id=attempt_id)

    async def _begin(
        self, session: AsyncSession, call_id: UUID
    ) -> tuple[OutboundLine, PhoneCall] | None:
        """Everything is checked and reserved here, in one transaction before the request."""
        await calls.lock_spending(session)
        call = await calls.lock_call(session, call_id)
        if call is None or call.state is not CallState.QUEUED or call.source != CallSource.PHONE:
            return None
        if call.run_id is None or call.contact_id is None:
            return None
        # Before the person: reading a call and stopping its number are one commit. The other way
        # round, that commit could fall between the two questions and both would find nothing.
        earlier = await self._earlier_call(session, call.contact_id)
        person = await repository.person(session, call.run_id, call.contact_id)
        line = self.settings.outbound_line
        now = self.clock()
        if person is None or line is None:
            _cancel(call, NotCalled.NOT_SET_UP)
            return None
        asked = replace(facts(person), earlier_call=earlier)
        verdict = may_dial(asked, await self._line(session, now), now)
        if isinstance(verdict, Wait):
            raise NotYet(verdict.reason, verdict.until)
        if verdict:
            _cancel(call, verdict)
            return None
        nonce = new_token()
        call.state, call.started_at, call.nonce_hash = CallState.DIALING, now, digest(nonce)
        log_event("call.dialing", call_id=call.id, attempt=call.attempt)
        spec = PlaybookSpec.model_validate(call.playbook_spec)
        stock = await stock_note(session, spec, room_for_stock(spec))
        return line, self._request(call, spec, person, nonce, stock)

    async def _earlier_call(self, session: AsyncSession, contact_id: UUID) -> EarlierCall | None:
        phone_hash = await repository.phone_hash(session, contact_id)
        async with across_businesses(session):
            return await repository.earlier_call(session, phone_hash)

    async def _line(self, session: AsyncSession, now: datetime) -> Line:
        # All businesses share one phone line.
        async with across_businesses(session):
            ringing = await repository.calls_ringing(session, since=now - _LONGEST_CALL)
        return Line(
            problem=phone_problem(self.settings, may_reach_people=await may_reach_people(session)),
            calls_now=ringing,
            is_over_cap=await cap_passed(session, self.settings.spend_caps) is not None,
        )

    def _request(
        self, call: Call, spec: PlaybookSpec, person: AnyRow, nonce: str, stock: str
    ) -> PhoneCall:
        return PhoneCall(
            to=open_phone(person.phone_encrypted, person.phone_hash, self.settings),
            first_words=spoken_opening(spec, person.message),
            language=spec.languages[0].spoken_name,
            # The agent's own greeting is `opening`. Should Sarvam ignore the first words above,
            # the AI and recording notice is still spoken (SECURITY C4).
            variables={
                "opening": spoken_opening(spec),
                "business": str(call.business_id),
                **agent_variables(spec, stock),
            },
            webhook_url=f"{self.settings.app_origin}{OUTCOME_PATH}",
            webhook_metadata={"call_id": str(call.id), "nonce": nonce},
        )

    async def _close(self, call_id: UUID, refusal: NotCalled | None) -> None:
        """Without a refusal, the phone may have rung."""
        async with self.sessions() as session, session.begin():
            call = await calls.lock_call(session, call_id)
            # The webhook may already have told us how the call ended.
            if call is None or call.state is not CallState.DIALING:
                return
            if refusal:
                _cancel(call, refusal)
            else:
                call.state = CallState.DIAL_UNKNOWN


async def businesses_to_settle(session: AsyncSession) -> Sequence[UUID]:
    """Across businesses."""
    return await repository.businesses_without_job(session, PLACE_CALL)


async def settle_dialling(session: AsyncSession) -> None:
    """Calls whose job ended without a result: the worker stopped, or could not save it."""
    for call in await repository.lock_without_job(session, PLACE_CALL):
        if call.state is CallState.QUEUED:
            _cancel(call, NotCalled.WORKER_STOPPED)
        else:
            call.state = CallState.DIAL_UNKNOWN
            log_event("call.dial_unknown", call_id=call.id, error="worker_stopped")


def _cancel(call: Call, refusal: NotCalled) -> None:
    call.state, call.refusal, call.cost_paise = CallState.CANCELLED, refusal, 0
    call.started_at, call.nonce_hash = None, None
    log_event("call.cancelled", call_id=call.id, reason=refusal)
