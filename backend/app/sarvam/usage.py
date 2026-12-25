"""What each model request costs, counted before it is sent (SECURITY B3, M5)."""

from dataclasses import dataclass
from math import ceil
from time import monotonic
from uuid import UUID

from sqlalchemy import update

from app.calls.repository import lock_spending, spent_paise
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

    def paise(self, input_tokens: int, output_tokens: int) -> int:
        """Rounded up, so many small requests are never counted as free."""
        return ceil((input_tokens * self.input + output_tokens * self.output) / 10_000)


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
    def __init__(self, sessions: SessionFactory, cap_paise: int) -> None:
        self._sessions = sessions
        self._cap_paise = cap_paise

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
            await lock_spending(session)
            if await spent_paise(session) + worst_paise > self._cap_paise:
                raise OutOfCredits("spend_cap")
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
