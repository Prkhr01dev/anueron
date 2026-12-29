"""One live call: carries messages between a browser and Sarvam until a side or time ends it."""

import asyncio
from collections.abc import Awaitable, Callable, Coroutine
from contextlib import suppress
from enum import StrEnum

from starlette.websockets import WebSocket, WebSocketDisconnect, WebSocketDisconnected
from websockets.asyncio.client import ClientConnection
from websockets.exceptions import ConnectionClosed

from app.calls import messages, repository
from app.calls.browser import LiveCall
from app.calls.ending import finish
from app.calls.starting import StartingCalls
from app.core.deps import SessionFactory
from app.core.external import ExternalFailure, OutOfCredits
from app.core.logging import log_event
from app.sarvam.agents import VoiceAgents

# Sarvam must confirm the call this soon. Until it does, there is nothing to record or bill.
CONNECT_SECONDS = 15
_GOODBYE_SECONDS = 2
# How long a call may go on after its tester signs out or loses access.
RECHECK_SECONDS = 5
# Twice what live audio needs, plus a start for sound recorded while connecting.
_CHARACTERS_PER_SECOND, _HEAD_START_SECONDS = 85_000, 10


class Reason(StrEnum):
    """Why a call ended. The browser sees it as the close reason."""

    COMPLETED = "completed"
    NO_CREDITS = "no_credits"
    NOT_ALLOWED = "not_allowed"
    TIME_LIMIT = "time_limit"
    UNAVAILABLE = "unavailable"


_CLOSE_CODES = {Reason.NOT_ALLOWED: 1008, Reason.NO_CREDITS: 1011, Reason.UNAVAILABLE: 1011}


async def carry(
    browser: WebSocket,
    call: LiveCall,
    sessions: SessionFactory,
    agents: VoiceAgents,
    starting: StartingCalls,
) -> None:
    opened = asyncio.Event()
    try:
        await browser.accept()
        reason = await _talk(browser, call, sessions, agents, starting, opened)
    finally:
        # Shielded, so the call is settled even when the server cancels this task.
        await asyncio.shield(_finish(sessions, call, opened=opened.is_set()))
    log_event("call.disconnected", call_id=call.id, reason=reason)
    with suppress(WebSocketDisconnect, WebSocketDisconnected):
        await browser.close(_CLOSE_CODES.get(reason, 1000), reason)


async def _finish(sessions: SessionFactory, call: LiveCall, *, opened: bool) -> None:
    async with sessions() as session:
        await finish(session, call.id, opened=opened)


async def _talk(
    browser: WebSocket,
    call: LiveCall,
    sessions: SessionFactory,
    agents: VoiceAgents,
    starting: StartingCalls,
    opened: asyncio.Event,
) -> Reason:
    ends = asyncio.get_running_loop().time() + call.limit.total_seconds()
    briefing = messages.briefing(call.spec, call.business_id, call.message, call.stock)

    async def connected(interaction_id: str) -> None:
        async with sessions() as session, session.begin():
            await repository.save_interaction(session, call.id, interaction_id)
        limit.reschedule(ends)

    try:
        async with (
            asyncio.timeout(CONNECT_SECONDS) as limit,
            agents.call(call.id) as sarvam,
        ):
            opened.set()
            try:
                start = messages.start_message(
                    call.spec, call.business_id, call.message, call.stock
                )
                # Only now, and not during the goodbye, so that a turn is as short as it can be.
                async with starting.next(call.id, briefing) as started:
                    await sarvam.send(start)
                    return await _first_to_end(
                        _from_browser(browser, sarvam),
                        _from_sarvam(sarvam, browser, call, connected, started),
                        _until_not_allowed(sessions, call),
                    )
            finally:
                await _say_goodbye(sarvam)
    except TimeoutError:
        return Reason.TIME_LIMIT if limit.when() == ends else Reason.UNAVAILABLE
    except WebSocketDisconnect:
        return Reason.COMPLETED
    except ConnectionClosed:
        return Reason.UNAVAILABLE
    except ExternalFailure as failure:
        log_event("call.refused", call_id=call.id, error=failure.code)
        return Reason.NO_CREDITS if isinstance(failure, OutOfCredits) else Reason.UNAVAILABLE


async def _first_to_end(*directions: Coroutine[None, None, Reason]) -> Reason:
    tasks = [asyncio.create_task(direction) for direction in directions]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        return done.pop().result()
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def _from_browser(browser: WebSocket, sarvam: ClientConnection) -> Reason:
    clock = asyncio.get_running_loop().time
    began, characters = clock(), 0
    while (received := await browser.receive())["type"] != "websocket.disconnect":
        text = received.get("text") or ""
        characters += len(text)
        if characters > _CHARACTERS_PER_SECOND * (clock() - began + _HEAD_START_SECONDS):
            return Reason.NOT_ALLOWED
        try:
            message = messages.from_browser(text)
        except messages.NotAllowed:
            return Reason.NOT_ALLOWED
        if isinstance(message, messages.BrowserEnd):
            break
        if not isinstance(message, messages.BrowserStart):
            await sarvam.send(message.model_dump_json())
    return Reason.COMPLETED


async def _until_not_allowed(sessions: SessionFactory, call: LiveCall) -> Reason:
    while True:
        await asyncio.sleep(RECHECK_SECONDS)
        async with sessions() as session:
            if not await repository.tester_may_go_on(session, call.id):
                return Reason.NOT_ALLOWED


async def _from_sarvam(
    sarvam: ClientConnection,
    browser: WebSocket,
    call: LiveCall,
    connected: Callable[[str], Awaitable[None]],
    started: Callable[[], None],
) -> Reason:
    confirmed = False
    async for data in sarvam:
        message = messages.from_sarvam(data)
        # Until it confirms the call, Sarvam sends sound at 8000, which the SDK would play too fast.
        if message is None or (isinstance(message, messages.AudioOut) and not confirmed):
            continue
        if isinstance(message, messages.Connected):
            confirmed = True
            await connected(message.interaction_id)
            message = message.under_our_id(call.id)
        elif isinstance(message, messages.AudioOut):
            started()
        await browser.send_text(message.model_dump_json(exclude_none=True))
        if isinstance(message, messages.Ended):
            break
    return Reason.COMPLETED if confirmed else Reason.UNAVAILABLE


async def _say_goodbye(sarvam: ClientConnection) -> None:
    """Asks Sarvam to end the call, and with it the billing, however ours ended."""
    with suppress(ConnectionClosed, TimeoutError):
        async with asyncio.timeout(_GOODBYE_SECONDS):
            await sarvam.send(messages.end_message())
