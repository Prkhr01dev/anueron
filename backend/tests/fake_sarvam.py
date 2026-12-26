"""Sarvam as our code sees it: a real local WebSocket server and an in-memory HTTP transport.

It follows the public docs and the source of `@sarvam/voice-agents-sdk` 0.0.42.
"""

import io
import json
import socket
import threading
import wave
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import Any, Literal

import httpx
from pydantic import SecretStr
from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Request, Response
from websockets.sync.server import ServerConnection, serve

from app.core.config import SarvamAccount

Json = dict[str, Any]

ACCOUNT = SarvamAccount(
    speech_key=SecretStr("speech-key-sentinel"),
    agents_key=SecretStr("agents-key-sentinel"),
    org_id="real-org",
    workspace_id="real-workspace",
    agent_id="real-agent",
    agent_version=7,
)
INTERACTION = "20261225/real1234-11:24:09-interaction"
SIGNED_URL = "wss://media.apps.sarvam.ai/live?signature=signed-sentinel%2B1"
# None of these may ever reach a browser or a log.
SECRETS = (
    ACCOUNT.speech_key.get_secret_value(),
    ACCOUNT.agents_key.get_secret_value(),
    ACCOUNT.org_id,
    ACCOUNT.workspace_id,
    ACCOUNT.agent_id,
    INTERACTION,
    "signed-sentinel",
    "reference-sentinel",
    "variable-sentinel",
)


def server_message(kind: str, **fields: object) -> str:
    return json.dumps({"type": f"server.{kind}", "origin": "server", "timestamp": 1.5, **fields})


CONNECTED = server_message(
    "action.interaction_connected",
    interaction_id=INTERACTION,
    reference_id="reference-sentinel",
    agent_variables={"goal": "variable-sentinel"},
)
ENDED = server_message("action.interaction_end")


def stereo(milliseconds: int = 1000, *, channels: int = 2, width: int = 2) -> bytes:
    file = io.BytesIO()
    with wave.open(file, "wb") as audio:
        audio.setnchannels(channels)
        audio.setsampwidth(width)
        audio.setframerate(8000)
        audio.writeframes(b"\x01" * (8 * milliseconds * channels * width))
    return file.getvalue()


def word(text: str, start: float | None, end: float | None) -> Json:
    return {"text": text, "start": start, "end": end}


@dataclass
class FakeSarvam:
    says: list[str] = field(default_factory=lambda: [CONNECTED])
    """Sent once the start message has arrived."""
    leaves: Literal["politely", "abruptly"] | None = None
    """What it does after that. Otherwise it stays until the other side leaves."""
    refuses: bool = False
    signed_url: str = SIGNED_URL
    errors: dict[str, int] = field(default_factory=dict)
    """Status to answer with, by a part of the path."""
    recording: bytes = field(default_factory=stereo)
    words: dict[str, list[Json]] = field(default_factory=dict)
    """What each uploaded file says."""
    interactions: list[Json] = field(default_factory=list)
    """What the list of conversations holds."""
    attempts: list[Json] = field(default_factory=list)
    """What the list of diallings holds."""
    before_answer: Callable[[Json], None] = lambda _: None
    """Runs while a request to ring someone is under way. It may raise what the network would."""
    dial_reply: Json = field(default_factory=lambda: {"attempt_id": "attempt-1"})
    job_state: str = "Completed"
    output_names: Sequence[str] = ("contact.wav", "agent.wav")
    chat_answers: list[Json | str] = field(default_factory=list)
    """What the chat model writes, one per request. The last is repeated."""
    chat: Callable[[Json], Json | str] | None = None
    """Works out the answer from the request instead, for whole conversations."""
    chat_ends: list[str] = field(default_factory=lambda: ["stop"])
    """Why it stopped, one per request. The last is repeated."""
    prism: float | Callable[[Json], float] = 0.95
    """The probability of "yes", or how to work it out from a question's instructions."""
    vector: Callable[[str], list[float]] = lambda _: [1.0] + [0.0] * 767
    """The embedding of a text."""
    requests: list[httpx.Request] = field(default_factory=list)
    connected_to: list[str] = field(default_factory=list)
    received: list[Json] = field(default_factory=list)
    storage: str = "https://storage.example"
    port: int = 0

    @property
    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self._answer)

    async def connect(self, url: str) -> ClientConnection:
        self.connected_to.append(url)
        return await connect(f"ws://127.0.0.1:{self.port}")

    def count(self, part: str) -> int:
        return sum(part in request.url.path for request in self.requests)

    def _answer(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        for part, status in self.errors.items():
            if part in path:
                return httpx.Response(status)
        match request.url.host:
            case "apps.sarvam.ai":
                assert request.headers["X-API-Key"] == ACCOUNT.agents_key.get_secret_value()
                return self._voice_agents(request)
            case "api.sarvam.ai":
                key = request.headers["api-subscription-key"]
                assert key == ACCOUNT.speech_key.get_secret_value()
                answers = {
                    "/v2/chat/completions": self._chat,
                    "/v2/systemone": self._decide,
                    "/v2/embeddings": self._embed,
                }
                return httpx.Response(200, json=answers.get(path, self._speech)(request))
            case "storage.example":
                assert "api-subscription-key" not in request.headers
                words = self.words.get(path.strip("/"), [])
                text = " ".join(each["text"] for each in words)
                return httpx.Response(200, json={"transcript": text, "words": words})
        raise AssertionError(f"unexpected host {request.url.host}")

    def _voice_agents(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if "/recordings/" in path:
            return httpx.Response(200, content=self.recording)
        if path.endswith("/outbounds"):
            self.before_answer(json.loads(request.content))
            return httpx.Response(200, json=self.dial_reply)
        if path.endswith(("/interactions", "/attempts")):
            listed = self.attempts if path.endswith("/attempts") else self.interactions
            start, size = (int(request.url.params[key]) for key in ("offset", "limit"))
            return httpx.Response(200, json={"items": listed[start : start + size]})
        reply = {"url": self.signed_url, "reference_id": "reference-sentinel"}
        return httpx.Response(200, json=reply)

    def sent(self, part: str) -> list[Json]:
        return [
            json.loads(request.content) for request in self.requests if part in request.url.path
        ]

    def _chat(self, request: httpx.Request) -> Json:
        at = self.count("/chat/completions") - 1
        if self.chat:
            answer = self.chat(json.loads(request.content))
        else:
            answer = self.chat_answers[min(at, len(self.chat_answers) - 1)]
        content = answer if isinstance(answer, str) else json.dumps(answer, ensure_ascii=False)
        choice = {
            "index": 0,
            "message": {"role": "assistant", "content": content},
            "finish_reason": self.chat_ends[min(at, len(self.chat_ends) - 1)],
        }
        return {
            "id": "chat",
            "created": 1,
            "model": "sarvam-105b",
            "object": "chat.completion",
            "choices": [choice],
            "usage": {"prompt_tokens": 1500, "completion_tokens": 400, "total_tokens": 1900},
        }

    def _decide(self, request: httpx.Request) -> Json:
        answers = {
            key: {
                "type": "noul",
                "noul": self.prism(question["instructions"])
                if callable(self.prism)
                else self.prism,
            }
            for key, question in json.loads(request.content)["questions"].items()
        }
        usage = {"input_tokens": 1500, "output_tokens": 0}
        return {"model": "sarvam-prism", "answers": answers, "usage": usage}

    def _embed(self, request: httpx.Request) -> Json:
        texts = json.loads(request.content)["input"]
        data = [
            {"object": "embedding", "index": index, "embedding": self.vector(text)}
            for index, text in enumerate(texts)
        ]
        # Out of order on purpose: only `index` says which text a vector belongs to.
        usage = {"prompt_tokens": 100, "total_tokens": 100, "completion_tokens": 0}
        return {"object": "list", "model": "embeddinggemma-2", "data": data[::-1], "usage": usage}

    def _speech(self, request: httpx.Request) -> Json:
        body = json.loads(request.content or b"{}")
        links = {name: {"file_url": f"{self.storage}/{name}"} for name in _files(body)}
        return {
            "job_id": "job",
            "job_state": self.job_state,
            "created_at": "2026-12-25T10:30:00Z",
            "updated_at": "2026-12-25T10:30:00Z",
            "storage_container_type": "AWS",
            "upload_urls": links,
            "download_urls": links,
            "job_parameters": {},
            "job_details": [
                {
                    "inputs": [{"file_name": name, "file_id": "0"}],
                    "outputs": [{"file_name": name, "file_id": "0"}],
                    "state": "Success",
                }
                for name in self.output_names
            ],
        }


def _files(body: Json) -> Sequence[str]:
    files: Sequence[str] = body.get("files", [])
    return files


@contextmanager
def fake_sarvam() -> Iterator[FakeSarvam]:
    fake = FakeSarvam()

    def refuse(connection: ServerConnection, _: Request) -> Response | None:
        return connection.respond(HTTPStatus.FORBIDDEN, "") if fake.refuses else None

    def talk(connection: ServerConnection) -> None:
        with suppress(ConnectionClosed):
            fake.received.append(json.loads(connection.recv()))
            for message in fake.says:
                connection.send(message)
            if fake.leaves == "abruptly":
                connection.socket.shutdown(socket.SHUT_RDWR)
            elif not fake.leaves:
                fake.received.extend(json.loads(message) for message in connection)

    with serve(talk, "127.0.0.1", 0, process_request=refuse) as server:
        fake.port = server.socket.getsockname()[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield fake
        server.shutdown()
