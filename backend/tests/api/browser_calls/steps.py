"""What a tester does, as small steps the tests share."""

import time
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession
from starlette.testclient import WebSocketTestSession
from starlette.websockets import WebSocketDisconnect

from app.calls.models import Call, CallState
from app.jobs.models import Job
from tests.api.conftest import Headers

CALLS = "/api/v1/browser-calls"
Json = dict[str, Any]


def start(api: TestClient, playbook: Json, who: Headers) -> UUID:
    response = api.post(CALLS, json=playbook, headers=who)
    assert response.status_code == 201, response.text
    return UUID(response.json()["id"])


def ask_url(api: TestClient, call_id: UUID, who: Headers) -> Response:
    path = f"{CALLS}/{call_id}/sdk/orgs/x/workspaces/y/apps/z/url?interaction_type=call"
    response: Response = api.get(path, headers=who)
    return response


def ticket_url(api: TestClient, call_id: UUID, who: Headers) -> str:
    """The address as the SDK uses it, with its own parameters added."""
    response = ask_url(api, call_id, who)
    assert response.status_code == 200, response.text
    url: str = response.json()["url"]
    assert url.startswith("wss://anueron.test/api/v1/browser-calls/ws?ticket=")
    return f"{url.removeprefix('wss://anueron.test')}&user_identifier=x&interaction_type=call"


def read(db: DbSession, call_id: UUID) -> Call:
    """The call once its connection is settled, which happens just after the browser leaves."""
    for _ in range(100):
        db.expire_all()
        call = db.get_one(Call, call_id)
        db.rollback()
        if call.state is not CallState.IN_PROGRESS:
            return call
        time.sleep(0.05)
    raise AssertionError("the call was never settled")


def jobs(db: DbSession, call_id: UUID) -> list[str]:
    return list(db.scalars(select(Job.kind).where(Job.subject_id == call_id)))


def until_closed(socket: WebSocketTestSession) -> tuple[list[Json], WebSocketDisconnect]:
    seen: list[Json] = []
    with pytest.raises(WebSocketDisconnect) as closed:
        while True:
            seen.append(socket.receive_json())
    return seen, closed.value
