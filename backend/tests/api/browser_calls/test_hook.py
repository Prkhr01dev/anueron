"""Sarvam's `on_start` hook also runs for a browser call, and its answer replaces what we sent.

On 29 Dec 2026 a test call of one business therefore spoke for the business that owns the only
phone line, and offered its goods.
"""

import asyncio
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session as DbSession

from app.calls import starting as starting_module
from app.calls.incoming_schemas import Briefing
from app.calls.starting import StartingCalls
from tests.api.browser_calls.steps import Json, start, ticket_url, until_closed
from tests.api.conftest import VOICE_TOKEN, Headers
from tests.conftest import BUSINESS_ID
from tests.db.world import build_other_business
from tests.fake_sarvam import CONNECTED, FakeSarvam, server_message

START = "/api/v1/voice/on-start"
AGENT = {"Authorization": f"Bearer {VOICE_TOKEN}"}
END = {"type": "client.action.interaction_end", "origin": "client", "timestamp": 1}
SPEECH = server_message("media.audio_chunk", audio_base64="AAAA", format="audio/wav", status="x")


@pytest.fixture(autouse=True)
def _others_line(db: DbSession) -> None:
    """The only phone line belongs to another business."""
    build_other_business(db)
    db.commit()


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"agent_phone_number": "+919000000009"},
        {"user_identifier": ""},
        {"user_identifier": "ID", "agent_phone_number": "+919000000009"},
    ],
)
@pytest.mark.parametrize("says", [[CONNECTED], [CONNECTED, SPEECH]])
def test_the_hook_gets_the_briefing_of_the_browser_call_that_is_starting(
    api: TestClient, owner: Headers, playbook: Json, sarvam: FakeSarvam, body: Json, says: list[str]
) -> None:
    sarvam.says = says
    call_id = start(api, playbook, owner)
    with api.websocket_connect(ticket_url(api, call_id, owner)) as socket:
        for _ in says:
            socket.receive_json()
        if body.get("user_identifier"):
            body = body | {"user_identifier": str(call_id)}
        given = api.post(START, headers=AGENT, json=body)
        assert given.status_code == 200
        socket.send_json(END)
        until_closed(socket)
    sent = sarvam.received[0]
    assert given.json() == sent["agent_variables"] | {
        "opening": sent["initial_bot_message"],
        "manager_phone": "",
    }
    assert given.json()["business"] == str(BUSINESS_ID)


def test_the_briefing_is_gone_soon_after_the_agent_speaks(
    api: TestClient,
    owner: Headers,
    playbook: Json,
    sarvam: FakeSarvam,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(starting_module, "LATE_SECONDS", 0.0)
    sarvam.says = [CONNECTED, SPEECH]
    call_id = start(api, playbook, owner)
    with api.websocket_connect(ticket_url(api, call_id, owner)) as socket:
        for _ in sarvam.says:
            socket.receive_json()
        starting: StartingCalls = api.app.state.starting_calls  # type: ignore[attr-defined]
        time.sleep(0.2)
        assert starting.take() is None
        socket.send_json(END)
        until_closed(socket)


def test_a_hook_that_names_its_call_never_gets_another_ones_briefing(
    api: TestClient, owner: Headers, playbook: Json, sarvam: FakeSarvam
) -> None:
    sarvam.says = [CONNECTED]
    call_id = start(api, playbook, owner)
    with api.websocket_connect(ticket_url(api, call_id, owner)) as socket:
        socket.receive_json()
        over = api.post(START, headers=AGENT, json={"user_identifier": str(uuid4())})
        assert over.status_code == 404
        # A phone call that begins in the same moment: nobody has this number.
        phoned = {"user_identifier": "+919000000001", "agent_phone_number": "+919000000009"}
        assert api.post(START, headers=AGENT, json=phoned).status_code == 404
        ours = api.post(START, headers=AGENT, json={"user_identifier": str(call_id)})
        assert ours.json()["business"] == str(BUSINESS_ID)
        socket.send_json(END)
        until_closed(socket)
    after = api.post(START, headers=AGENT, json={"user_identifier": str(call_id)})
    assert after.status_code == 404


def test_a_call_that_stays_silent_does_not_keep_the_others_waiting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(starting_module, "TURN_SECONDS", 0.01)

    async def scenario() -> None:
        starting = StartingCalls()
        silent = uuid4()
        async with (
            starting.next(silent, briefing("silent")),
            asyncio.timeout(1),
            starting.next(uuid4(), briefing("next")),
        ):
            assert starting.of(silent) == briefing("silent")
            assert starting.take() == briefing("next")

    asyncio.run(scenario())


def briefing(business: str) -> Briefing:
    fields = dict.fromkeys(Briefing.model_fields, "")
    return Briefing(**fields | {"business": business})


def test_calls_that_start_together_never_get_each_others_briefing() -> None:
    async def scenario() -> None:
        starting, asked = StartingCalls(), []

        async def call(name: str) -> None:
            async with starting.next(uuid4(), briefing(name)):
                await asyncio.sleep(0)
                given = starting.take()
                asked.append((name, given and given.business))
                # The first call goes on while the others start.
                await asyncio.sleep(0.01)

        await asyncio.gather(*map(call, "abc"))
        assert asked == [(name, name) for name in "abc"]
        assert starting.take() is None

    asyncio.run(scenario())


def test_a_call_that_fails_or_gives_up_lets_the_next_one_start() -> None:
    async def scenario() -> None:
        starting = StartingCalls()
        with pytest.raises(TimeoutError):
            async with (
                starting.next(uuid4(), briefing("a")),
                asyncio.timeout(0.01),
                starting.next(uuid4(), briefing("b")),
            ):
                pytest.fail("two calls started at once")
        async with asyncio.timeout(1), starting.next(uuid4(), briefing("c")):
            given = starting.take()
        assert given == briefing("c")

    asyncio.run(scenario())
