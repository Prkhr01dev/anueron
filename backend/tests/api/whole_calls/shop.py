"""A small business that takes whole calls. Only Sarvam is made up, as in `fake_sarvam`."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from typing import Any
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.actions.models import Approval
from app.calls.models import Call
from app.commerce.models import Order, Product, StockMovement
from app.playbooks.spec import PlaybookSpec
from tests.api.browser_calls.steps import read, start, ticket_url, until_closed
from tests.api.conftest import Headers
from tests.api.test_incoming_calls import (
    AGENT,
    OUR_NUMBER,
    START,
    assign,
    backdate,
    deliver,
    payload,
)
from tests.fake_sarvam import CONNECTED, FakeSarvam, stereo, word

Json = dict[str, Any]
Work = Callable[[], None]
STOCK, ORDERED = 100, 10
LINE_MS = 4000
END = {"type": "client.action.interaction_end", "origin": "client", "timestamp": 1}


class Way(StrEnum):
    BROWSER = "browser"
    PHONE = "phone"


def reply_to(question: Json, called_on: date) -> tuple[str, Any]:
    """What our contact says to a question of this type, and the value that it means."""
    match question["type"]:
        case "line_items":
            return "वॉशिंग पाउडर दस पैकेट", ORDERED
        case "address":
            return "मकान 12, नीम गली", "मकान 12, नीम गली"
        case "date":
            return "कल", (called_on + timedelta(days=1)).isoformat()
        case "number":
            return f"{question['max']:g}", question["max"]
        case "choice":
            return question["options"][0], question["options"][0]
        case _:
            return "पाउडर जल्दी ख़त्म हो जाता है", "पाउडर जल्दी ख़त्म हो जाता है"


def write_values(request: Json) -> Json:
    """The model's answer, worked out only from the questions and the transcript it was sent."""
    data = json.loads(request["messages"][-1]["content"])
    called_on = date.fromisoformat(data["called_on"].partition(",")[0])
    answers = {}
    for question in data["questions"]:
        words, value = reply_to(question, called_on)
        said = [each["id"] for each in data["transcript"] if each["text"] == words]
        cited = [{"id": said[0], "quote": words}]
        if question["type"] == "line_items":
            item = {"name": "वॉशिंग पाउडर", "product": None, "quantity": value, "unit": "पैकेट"}
            answers[question["key"]] = {
                "items": [item | {"evidence": cited}],
                "evidence": [],
                "status": "stated",
            }
        else:
            answers[question["key"]] = {"evidence": cited, "value": value, "status": "stated"}
    return answers


@dataclass(frozen=True)
class Talk:
    call_id: UUID
    told: Json
    """The opening and the variables that the agent received."""


@dataclass(frozen=True)
class Shop:
    api: TestClient
    owner: Headers
    db: DbSession
    sarvam: FakeSarvam
    powder: UUID

    def publish(self, body: Json) -> str:
        created = self.api.post("/api/v1/playbooks", json=body, headers=self.owner)
        assert created.status_code == 201, created.text
        playbook_id: str = created.json()["id"]
        self._publish(playbook_id, version=1)
        backdate(self.db, UUID(playbook_id))
        return playbook_id

    def _publish(self, playbook_id: str, version: int) -> None:
        path, seen = f"/api/v1/playbooks/{playbook_id}/publish", {"version": version, "revision": 1}
        assert self.api.post(path, json=seen, headers=self.owner).status_code == 200

    def _publish_another_version(self, playbook_id: str, body: Json) -> None:
        """In the middle of a call, which must go on with its own."""
        spec = body | {"goal": "Say only goodbye.", "actions": [], "notify": []}
        edit = {"version": 1, "revision": 1, "spec": spec}
        path = f"/api/v1/playbooks/{playbook_id}/draft"
        assert self.api.put(path, json=edit, headers=self.owner).status_code == 200
        self._publish(playbook_id, version=2)

    def call(self, way: Way, body: Json, during: Callable[[Json], None] = lambda _: None) -> Talk:
        """From the first ring until somebody hangs up. `during` gets what the agent was told."""
        playbook_id = self.publish(body)
        talk = self._browser_call if way is Way.BROWSER else self._phone_call
        return talk(playbook_id, body, during)

    def _browser_call(self, playbook_id: str, body: Json, during: Callable[[Json], None]) -> Talk:
        self.sarvam.says = [CONNECTED]
        call_id = start(self.api, {"playbook_id": playbook_id, "version": 1}, self.owner)
        self._publish_another_version(playbook_id, body)
        with self.api.websocket_connect(ticket_url(self.api, call_id, self.owner)) as socket:
            socket.receive_json()
            first = self.sarvam.received[0]
            told = {"opening": first["initial_bot_message"], **first["agent_variables"]}
            during(told)
            socket.send_json(END)
            until_closed(socket)
        read(self.db, call_id)
        return Talk(call_id, told)

    def _phone_call(self, playbook_id: str, body: Json, during: Callable[[Json], None]) -> Talk:
        assert assign(self.api, self.owner, OUR_NUMBER, {"id": playbook_id}).status_code == 204
        began = datetime.now(UTC) - timedelta(minutes=1)
        briefing = self.api.post(START, headers=AGENT, json={"agent_phone_number": OUR_NUMBER})
        assert briefing.status_code == 200
        self._publish_another_version(playbook_id, body)
        during(briefing.json())
        times = {"start_datetime": began.isoformat(), "end_datetime": datetime.now(UTC).isoformat()}
        assert deliver(self.api, payload(**times)).status_code == 204
        call_id = self.db.scalars(select(Call.id)).one()
        self.db.rollback()
        return Talk(call_id, briefing.json())

    def records(self, spec: PlaybookSpec) -> list[str]:
        """Gives the call a recording in which every question is answered. Returns its lines."""
        script: list[str] = []
        for question in spec.model_dump(mode="json")["fields"]:
            script += [question["ask"], reply_to(question, date.min)[0]]
        script += ["तो सब लिख लिया। सही है?", "जी हाँ", "मैनेजर देखकर पक्का करेंगे। नमस्ते।"]
        self.sarvam.recording = stereo(len(script) * LINE_MS)
        for file, first in (("agent.wav", 0), ("contact.wav", 1)):
            self.sarvam.words[file] = [
                word(text, at * 4 + place / 10, at * 4 + place / 10 + 0.1)
                for at in range(first, len(script), 2)
                for place, text in enumerate(script[at].split())
            ]
        return script

    def get(self, path: str) -> Json:
        response = self.api.get(f"/api/v1/{path}", headers=self.owner)
        assert response.status_code == 200, response.text
        found: Json = response.json()
        return found

    def business(self) -> Json:
        """Everything that only an approval may change."""
        self.db.rollback()
        rows = {
            table.__tablename__: self.db.scalar(select(func.count()).select_from(table))
            for table in (Order, StockMovement, Approval)
        }
        stock = self.db.execute(select(Product.name, Product.available))
        return rows | {name: available for name, available in stock}
