"""`make smoke-live` against a fake Sarvam. The real one costs money, so nobody runs it here."""

import asyncio
import io
import json
import wave
from base64 import b64encode
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session as DbSession

from app.core.config import Settings
from app.core.deps import SessionFactory
from tests import smoke_live
from tests.conftest import BUSINESS_ID
from tests.fake_sarvam import ACCOUNT, SECRETS, FakeSarvam, Json, word

STEPS = (
    "Speak a made-up order",
    "Time every word",
    "Read product, quantity and unit",
    "Verify the value",
    "Cut the clip",
)
SPOKEN = smoke_live.ORDER.split()


def wav(seconds: float = 4, rate: int = smoke_live.RATE) -> bytes:
    file = io.BytesIO()
    with wave.open(file, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        audio.writeframes(b"\x01\x00" * round(rate * seconds))
    return file.getvalue()


class SpeakingSarvam(FakeSarvam):
    """Also speaks, and gives back whatever files it was sent."""

    sound = wav()

    def _speech(self, request: httpx.Request) -> Json:
        if request.url.path == "/text-to-speech":
            return {"request_id": "r", "audios": [b64encode(self.sound).decode()]}
        if files := json.loads(request.content or b"{}").get("files"):
            self.output_names = files
        return super()._speech(request)


def answer(quantity: float = 12, name: str = "वॉशिंग पाउडर", unit: str | None = "पैकेट") -> Json:
    blank: Json = {"status": "not_stated", "evidence": [], "value": None}
    line = {
        "name": name,
        "product": None,
        "quantity": quantity,
        "unit": unit,
        "evidence": [{"id": "u1", "quote": " ".join(SPOKEN)}],
    }
    items = {"status": "stated", "evidence": [], "items": [line]}
    return {"items": items, "needed_by": blank, "deliver_to": blank}


@pytest.fixture
def speaking() -> SpeakingSarvam:
    """Speech starts after a second of silence, 4 seconds of question and another second."""
    order = [word(text, 6 + at / 3, 6.2 + at / 3) for at, text in enumerate(SPOKEN)]
    return SpeakingSarvam(
        words={
            "agent.wav": [word("जी,", 1, 1.5), word("लिखूँ?", 1.6, 2)],
            "contact.wav": order,
            "c.wav": [word("बारह", 1, 1.2), word("पैकेट", 1.3, 1.6)],
        },
        chat_answers=[answer()],
    )


@pytest.fixture
def smoke(
    sync_engine: Engine,
    session_factory: SessionFactory,
    speaking: SpeakingSarvam,
    tmp_path: Path,
) -> Callable[[], bool]:
    key = "e" * 43 + "="
    settings = Settings(
        database_url="unused",
        app_origin="http://localhost",
        phone_encryption_key=key,
        phone_hash_key="h" * 43 + "=",
    )

    def run() -> bool:
        with DbSession(sync_engine) as db, db.begin():
            shop = smoke_live.open_shop(db, BUSINESS_ID)
        work = smoke_live.run(
            settings, ACCOUNT, session_factory, shop, tmp_path, speaking.transport
        )
        return asyncio.run(work)

    return run


def test_every_step_passes_and_nobody_is_called(
    smoke: Callable[[], bool], speaking: SpeakingSarvam, capsys: pytest.CaptureFixture[str]
) -> None:
    assert smoke()
    shown = capsys.readouterr().out
    assert [line.split(":")[0] for line in shown.splitlines()[:-1]] == [f"pass  {n}" for n in STEPS]
    assert {request.url.host for request in speaking.requests} == {
        "api.sarvam.ai",
        "storage.example",
    }
    # The clip is really listened to again, and only the contact's side of it.
    assert speaking.output_names == ["c.wav"]
    assert [each["model"] for each in speaking.sent("/text-to-speech")] == ["bulbul:v4-flash"] * 2
    assert not any(secret in shown for secret in SECRETS)


def _too_long(sarvam: SpeakingSarvam) -> None:
    sarvam.sound = wav(20)


def _other_format(sarvam: SpeakingSarvam) -> None:
    sarvam.sound = wav(rate=8000)


def _no_wav(sarvam: SpeakingSarvam) -> None:
    sarvam.sound = b"no sound"


def _no_time(sarvam: SpeakingSarvam) -> None:
    sarvam.words["contact.wav"][2] = word("दस", None, None)


def _silence(sarvam: SpeakingSarvam) -> None:
    sarvam.words["contact.wav"] = []


def _first_quantity(sarvam: SpeakingSarvam) -> None:
    sarvam.chat_answers = [answer(quantity=10)]


def _other_product(sarvam: SpeakingSarvam) -> None:
    sarvam.chat_answers = [answer(name="साबुन")]


def _other_unit(sarvam: SpeakingSarvam) -> None:
    sarvam.chat_answers = [answer(unit="कार्टन")]


def _unsure(sarvam: SpeakingSarvam) -> None:
    sarvam.prism = 0.5


def _clip_of_something_else(sarvam: SpeakingSarvam) -> None:
    sarvam.words["c.wav"] = [word("दस", 1, 1.2)]


@pytest.mark.parametrize(
    ("break_it", "failing", "why"),
    [
        (_too_long, 0, "43.0 s, too long"),
        (_other_format, 0, "not in the format"),
        (_no_wav, 0, "did not send a WAV"),
        (_no_time, 1, "no usable time"),
        (_silence, 1, "no word of the contact"),
        (_first_quantity, 2, "the quantity is 10"),
        (_other_product, 2, "the product is not known"),
        (_other_unit, 2, "the unit is not a packet"),
        (_unsure, 3, "not_sure"),
        (_clip_of_something_else, 4, "not heard in the clip"),
    ],
)
def test_the_first_wrong_step_ends_it(
    smoke: Callable[[], bool],
    speaking: SpeakingSarvam,
    capsys: pytest.CaptureFixture[str],
    break_it: Callable[[SpeakingSarvam], None],
    failing: int,
    why: str,
) -> None:
    break_it(speaking)
    assert not smoke()
    lines = capsys.readouterr().out.splitlines()
    marks = ["pass"] * failing + ["FAIL"] + ["----"] * (4 - failing)
    assert [line[:4] for line in lines] == marks
    assert why in lines[failing]


@pytest.mark.parametrize(
    ("path", "failing"),
    [("/text-to-speech", 0), ("/speech-to-text", 1), ("/chat/completions", 2), ("/systemone", 3)],
)
def test_without_credits_it_stops_at_once(
    smoke: Callable[[], bool],
    speaking: SpeakingSarvam,
    capsys: pytest.CaptureFixture[str],
    path: str,
    failing: int,
) -> None:
    speaking.errors = {path: 402}
    assert not smoke()
    assert "no credits left (402)" in capsys.readouterr().out.splitlines()[failing]
    assert speaking.count(path) == 1
    assert path in speaking.requests[-1].url.path


def test_nothing_starts_without_a_yes(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def never() -> None:
        raise AssertionError("it went on")

    monkeypatch.setenv("CI", "true")
    monkeypatch.setattr(smoke_live, "load_settings", never)
    assert smoke_live.main(["--yes"]) == 2

    monkeypatch.delenv("CI")
    key = Settings.model_construct(sarvam_api_key=ACCOUNT.speech_key)
    monkeypatch.setattr(smoke_live, "load_settings", lambda: key)
    monkeypatch.setattr(smoke_live, "temporary_database", never)
    monkeypatch.setattr("builtins.input", lambda _: "no")
    assert smoke_live.main([]) == 2
    shown = capsys.readouterr().out
    assert f"about {smoke_live.LIKELY_PAISE} paise" in shown
    assert "Nothing was spent" in shown
