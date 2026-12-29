"""Which browser call Sarvam is starting, so its `on_start` hook gets that call's briefing.

The hook runs for browser calls too, and its answer replaces the variables we sent. Without this,
every browser call spoke for the business that owns the only phone line.

A hook that sends the caller's identifier names the call exactly, as a browser call goes by our own
ID. One that does not gets the briefing of whichever call is starting, so calls start one at a
time. A number in the hook does not prove a phone call: on 29 Dec 2026 a browser call was still
briefed for the phone line. All of it lives in memory, as the API runs as one process.
"""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from starlette.requests import HTTPConnection

from app.calls.incoming_schemas import Briefing

# After the agent's first sound, for a hook that is late.
LATE_SECONDS = 3.0
# In all. A call that stays silent must not keep everyone else waiting.
TURN_SECONDS = 8.0


class StartingCalls:
    def __init__(self) -> None:
        self._turn = asyncio.Lock()
        self._starting: UUID | None = None
        self._briefings: dict[UUID, Briefing] = {}

    @asynccontextmanager
    async def next(self, call_id: UUID, briefing: Briefing) -> AsyncIterator[Callable[[], None]]:
        """Waits for its turn, which ends when the hook has asked.

        Call what it yields when the agent speaks: the turn then ends soon, with or without a hook.
        """
        await self._turn.acquire()
        self._starting = call_id
        self._briefings[call_id] = briefing
        clock = asyncio.get_running_loop()
        latest = clock.call_later(TURN_SECONDS, self._end, call_id)
        try:
            yield lambda: self._end_soon(call_id)
        finally:
            latest.cancel()
            self._end(call_id)
            del self._briefings[call_id]

    def take(self) -> Briefing | None:
        """For a hook that names no call, once for each call."""
        return self.of(self._starting) if self._starting else None

    def of(self, call_id: UUID) -> Briefing | None:
        """For a hook that names the call, as long as the call goes on."""
        self._end(call_id)
        return self._briefings.get(call_id)

    def _end_soon(self, call_id: UUID) -> None:
        if self._starting == call_id:
            asyncio.get_running_loop().call_later(LATE_SECONDS, self._end, call_id)

    def _end(self, call_id: UUID) -> None:
        if self._starting == call_id:
            self._starting = None
            self._turn.release()


def starting_calls(connection: HTTPConnection) -> StartingCalls:
    starting: StartingCalls = connection.app.state.starting_calls
    return starting


StartingCallsDep = Annotated[StartingCalls, Depends(starting_calls)]
