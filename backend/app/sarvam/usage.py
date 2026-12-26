"""What each model request costs, counted before it is sent (SECURITY B3, M5)."""

from dataclasses import dataclass
from math import ceil
from time import monotonic
from uuid import UUID

from sqlalchemy import update

from app.calls.spending import cap_in_the_way
from app.core.config import SpendCaps
from app.core.deps import SessionFactory
from app.core.external import OutOfCredits
from app.core.ids import new_id
from app.core.logging import log_event
from app.sarvam.models import UsageEvent


@dataclass(frozen=True)
class Price:
    """In rupees per million tokens, as Sarvam lists it."""

    input: float
    output: float
    cached: float | None = None
    """For input that repeats the start of an earlier request, such as our instructions."""

    def paise(self, input_tokens: int, output_tokens: int, *, cached: int = 0) -> int:
        """Rounded up, so many small requests are never counted as free."""
        known = self.input if self.cached is None else self.cached
        read = (input_tokens - cached) * self.input + cached * known
        return ceil((read + output_tokens * self.output) / 10_000)


@dataclass(frozen=True)
class Purpose:
    """What a request is for, as it is kept with the cost."""

    prompt_version: str
    call_id: UUID | None = None


@dataclass(frozen=True)
class Reservation:
    id: UUID
    began: float


class Spending:
    def __init__(self, sessions: SessionFactory, caps: SpendCaps) -> None:
        self._sessions = sessions
        self._caps = caps

    async def reserve(self, model: str, purpose: Purpose, worst_paise: int) -> Reservation:
        """Saved before the request. If we crash after it, the worst case stays counted."""
        event = UsageEvent(
            id=new_id(),
            call_id=purpose.call_id,
            model=model,
            prompt_version=purpose.prompt_version,
            cost_paise=worst_paise,
        )
        async with self._sessions() as session, session.begin():
            if cap := await cap_in_the_way(session, self._caps, worst_paise):
                raise OutOfCredits(cap)
            session.add(event)
        return Reservation(event.id, monotonic())

    async def settle(self, reservation: Reservation, **actual: int) -> None:
        latency_ms = round((monotonic() - reservation.began) * 1000)
        async with self._sessions() as session, session.begin():
            await session.execute(
                update(UsageEvent)
                .where(UsageEvent.id == reservation.id)
                .values(latency_ms=latency_ms, **actual)
            )
        log_event("model.used", usage_id=reservation.id, latency_ms=latency_ms, **actual)
