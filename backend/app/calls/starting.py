"""Which browser call Sarvam is starting now, so its `on_start` hook gets that call's briefing.

The hook runs for browser calls too, its answer replaces the variables we sent, and it names no
call. Without this, every browser call spoke for the business that owns the only phone line. Calls
therefore start one at a time. It lives in memory, as the API runs as one process.

A number in the hook proves no phone call: on 29 Dec 2026 a browser call was still briefed for the
phone line. So whichever call is starting here goes first.
"""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends
from starlette.requests import HTTPConnection

from app.calls.incoming_schemas import Briefing

# After the agent's first sound, for a hook that is late. It has taken about half a second.
LATE_SECONDS = 3.0


class StartingCalls:
    def __init__(self) -> None:
        self._turn = asyncio.Lock()
        self._briefing: Briefing | None = None

    @asynccontextmanager
    async def next(self, briefing: Briefing) -> AsyncIterator[Callable[[], None]]:
        """Waits for its turn, which ends when the hook has asked.

        Call what it yields when the agent speaks: the turn then ends soon, with or without a hook.
        """
        await self._turn.acquire()
        self._briefing = briefing
        try:
            yield lambda: self._end_soon(briefing)
        finally:
            self._end(briefing)

    def take(self) -> Briefing | None:
        """For the hook, once for each call."""
        briefing = self._briefing
        if briefing is not None:
            self._end(briefing)
        return briefing

    def _end_soon(self, briefing: Briefing) -> None:
        if self._briefing is briefing:
            asyncio.get_running_loop().call_later(LATE_SECONDS, self._end, briefing)

    def _end(self, briefing: Briefing) -> None:
        if self._briefing is briefing:
            self._briefing = None
            self._turn.release()


def starting_calls(connection: HTTPConnection) -> StartingCalls:
    starting: StartingCalls = connection.app.state.starting_calls
    return starting


StartingCallsDep = Annotated[StartingCalls, Depends(starting_calls)]
