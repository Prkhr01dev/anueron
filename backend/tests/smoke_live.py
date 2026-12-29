"""`make smoke-live`: one made-up order goes through the real Sarvam and our own call jobs.

It costs under two rupees, asks first, and stops at the first step that fails. It places no call,
sends no message, and works in a database and a folder of its own that are gone afterwards.
"""

import argparse
import asyncio
import io
import os
import sys
import wave
from array import array
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

import httpx
from alembic import command
from pydantic import SecretStr
from sqlalchemy import create_engine, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session as DbSession

from app.calls import repository as calls
from app.calls.jobs import transcribe
from app.calls.models import CallState
from app.calls.recording import duration_of, recording_path, replacing, split_channels
from app.core.config import REPO_ROOT, SarvamAccount, Settings, SpendCaps, load_settings
from app.core.db import create_engine as create_async_engine
from app.core.db import create_session_factory
from app.core.deps import SessionFactory
from app.core.external import ExternalFailure, OutOfCredits
from app.core.language import Language
from app.core.roles import Role
from app.core.tenancy import acting_for
from app.evidence import repository as evidence
from app.evidence.clips import clip_ranges
from app.evidence.jobs import EvidenceJobs
from app.evidence.models import FieldValue, ValueStatus
from app.evidence.numbers import numbers_in
from app.evidence.schemas import LineItem
from app.evidence.service import clip_of
from app.playbooks.files import read_playbooks
from app.playbooks.models import Playbook, PlaybookVersion
from app.registry import ITEMS, all_actions
from app.sarvam.chat import LanguageModels
from app.sarvam.models import UsageEvent
from app.sarvam.speech import SpeechToText, TextToSpeech, Word
from app.sarvam.usage import Spending
from tests.db.databases import alembic_config, temporary_database
from tests.db.world import add_business, new_call, product, save

VOICE_MODEL = "bulbul:v4-flash"
AGENT_VOICE, CONTACT_VOICE = "ritu_hi_conversation", "rahul_hi_conversational"
QUESTION = "जी, क्या ऑर्डर लिखूँ?"
ORDER = "वॉशिंग पाउडर दस पैकेट भेज दीजिए। नहीं, बारह पैकेट कर दीजिए।"
PRODUCT, UNIT, QUANTITY = "Washing powder", "packet", 12
RATE = 16_000  # As in Sarvam's recordings of browser calls.

# Pay as you go, without GST, as https://docs.sarvam.ai/api/pricing had it on 29 Dec 2026.
SPEAKING_PAISE = 200 / 1000  # for a character
LISTENING_PAISE = 49 / 60  # for a second of each channel
# What bounds the bill: a longer recording is never sent, and the models' requests stop at the cap.
LONGEST_MS = 30_000
MODELS_CAP_PAISE = 100

CHARACTERS = len(QUESTION) + len(ORDER)
# About 12 seconds on two channels and 6 seconds of clip. Six made-up calls cost 22 paise for the
# models on 26 Dec 2026 (Architecture, section 14), so one is about 4.
LIKELY_PAISE = round(CHARACTERS * SPEAKING_PAISE + 30 * LISTENING_PAISE + 4)
MOST_PAISE = round(
    CHARACTERS * SPEAKING_PAISE + 3 * LONGEST_MS / 1000 * LISTENING_PAISE + MODELS_CAP_PAISE
)


class Failed(Exception):
    """A step gave a wrong result. The text is ours, about our own made-up order."""


@dataclass(frozen=True)
class Shop:
    business_id: UUID
    call_id: UUID
    product_id: UUID


class _Listener(SpeechToText):
    """Ours, and it keeps the words: a call saves only the times of whole utterances."""

    heard: Sequence[Sequence[Word]] = ()

    async def transcribe(
        self,
        recordings: Sequence[Path],
        language: Language | None,
        *,
        batch_id: str | None,
        save_batch: Callable[[str], Awaitable[None]],
    ) -> list[list[Word]]:
        words = await super().transcribe(
            recordings, language, batch_id=batch_id, save_batch=save_batch
        )
        self.heard = words
        return words


def open_shop(db: DbSession, business_id: UUID) -> Shop:
    """One product, and a call whose recording is still to come."""
    playbooks = read_playbooks(REPO_ROOT / "playbooks").values()
    [spec] = [each for each in playbooks if each.key == "order-desk"]
    playbook = save(db, Playbook(key=spec.key, name=spec.name))
    version = save(db, PlaybookVersion(playbook_id=playbook.id, version=1, spec={}))
    item = save(db, product(name=PRODUCT, aliases=["वॉशिंग पाउडर"], unit=UNIT))
    call = new_call(
        version.id,
        playbook_spec=spec.model_dump(mode="json", by_alias=True),
        state=CallState.PROCESSING,
    )
    return Shop(business_id, save(db, call).id, item.id)


@dataclass
class Check:
    sessions: SessionFactory
    shop: Shop
    data: Path
    voice: TextToSpeech
    ear: _Listener
    jobs: EvidenceJobs
    listened_ms: int = field(default=0, init=False)
    words: Sequence[Word] = field(default=(), init=False)
    value: FieldValue | None = field(default=None, init=False)

    async def speak(self) -> str:
        """Sets the scene: a recording as Sarvam gives it, contact left and agent right."""
        agent = await self._say(QUESTION, AGENT_VOICE)
        contact = await self._say(ORDER, CONTACT_VOICE)
        with replacing(recording_path(self.data, self.shop.call_id)) as file:
            file.write(_as_call(agent, contact))
            length = duration_of(file)
        if length > LONGEST_MS:
            raise Failed(f"the recording has {length / 1000:.1f} s, too long to pay for")
        async with self.sessions() as session, session.begin():
            await calls.update_call(session, self.shop.call_id, recording_ms=length)
        self.listened_ms = 2 * length
        return f"{length / 1000:.1f} s of sound"

    async def time_words(self) -> str:
        await transcribe(self.sessions, self.ear, self.data, self.shop.call_id)
        self.words = contact = self.ear.heard[0]
        if not contact:
            raise Failed("no word of the contact was heard")
        if any(word.start is None or word.end is None or word.end < word.start for word in contact):
            raise Failed("a word has no usable time")
        return f"{len(contact)} words of the contact, each with its time"

    async def read(self) -> str:
        await self.jobs.extract(self.shop.call_id)
        values = await self._values()
        if any(value.status is ValueStatus.VERIFIED for value in values):
            raise Failed("a value was verified before the verification step")
        items = [value for value in values if value.field_key == "items"]
        if len(items) != 1:
            raise Failed(f"{len(items)} items were read instead of 1")
        [self.value] = items
        line = LineItem.model_validate(self.value.value or {})
        if line.item_id != self.shop.product_id:
            raise Failed(f"the product is {line.item or 'not known'}, not {PRODUCT}")
        if line.quantity != QUANTITY:
            raise Failed(f"the quantity is {line.quantity}, not {QUANTITY}")
        if not line.unit or line.item_quantity != QUANTITY:
            raise Failed(f"the unit is not a {UNIT}")
        return f"{PRODUCT}, {QUANTITY} {UNIT}s, not verified yet"

    async def verify(self) -> str:
        await self.jobs.verify(self.shop.call_id)
        [self.value] = [each for each in await self._values() if each.field_key == "items"]
        if self.value.status is not ValueStatus.VERIFIED:
            raise Failed(f"a person must look at it: {self.value.review_reason}")
        return f"verified, probability {self.value.prism_score:.2f}"

    async def cut_clip(self) -> str:
        assert self.value
        async with self.sessions() as session:
            passages = await evidence.passages(session, self.value.id, Role.OWNER)
            clip = await clip_of(session, self.data, passages)
        ranges = clip_ranges(passages, self.listened_ms // 2)
        spoken = [word for word in self.words if QUANTITY in numbers_in(word.text)]
        if not spoken or not any(
            start <= (spoken[-1].start or 0) * 1000 and (spoken[-1].end or 0) * 1000 <= end
            for start, end in ranges
        ):
            raise Failed("the clip leaves out the moment when the quantity was said")
        heard = await self._listen_to(clip)
        if QUANTITY not in numbers_in(" ".join(word.text for word in heard)):
            raise Failed("the quantity was not heard in the clip")
        return f"{duration_of(io.BytesIO(clip)) / 1000:.1f} s, and the quantity is heard in it"

    async def paise(self) -> float:
        """At the listed prices. Only the models' part is what Sarvam counted."""
        async with self.sessions() as session:
            models = await session.scalar(select(func.sum(UsageEvent.cost_paise)))
        return (
            CHARACTERS * SPEAKING_PAISE + self.listened_ms / 1000 * LISTENING_PAISE + (models or 0)
        )

    async def _say(self, text: str, speaker: str) -> array[int]:
        try:
            sound = await self.voice.speak(text, Language.HINDI, speaker, RATE)
            with wave.open(io.BytesIO(sound)) as audio:
                shape = audio.getnchannels(), audio.getsampwidth(), audio.getframerate()
                samples = array("h", audio.readframes(audio.getnframes()))
        except (wave.Error, EOFError, ValueError):
            raise Failed("Sarvam did not send a WAV file") from None
        if shape != (1, 2, RATE) or not samples:
            raise Failed("the sound is empty or not in the format we asked for")
        return samples

    async def _listen_to(self, clip: bytes) -> list[Word]:
        async def forget(_: str) -> None:
            """Nothing to resume: this check is never retried."""

        with TemporaryDirectory(dir=self.data) as folder:
            whole, contact, agent = (Path(folder) / f"{name}.wav" for name in ("clip", "c", "a"))
            whole.write_bytes(clip)
            split_channels(whole, left=contact, right=agent)
            self.listened_ms += duration_of(io.BytesIO(clip))
            [words] = await self.ear.transcribe([contact], None, batch_id=None, save_batch=forget)
        return words

    async def _values(self) -> Sequence[FieldValue]:
        async with self.sessions() as session:
            return await evidence.values_of(session, self.shop.call_id)


def _as_call(agent: array[int], contact: array[int]) -> bytes:
    """The question, then the order, with a second of silence around each."""
    pause = array("h", bytes(2 * RATE))
    left = pause + array("h", bytes(2 * len(agent))) + pause + contact + pause
    right = pause + agent + pause + array("h", bytes(2 * len(contact))) + pause
    both = array("h", bytes(4 * len(left)))
    both[::2], both[1::2] = left, right
    file = io.BytesIO()
    with wave.open(file, "wb") as audio:
        audio.setnchannels(2)
        audio.setsampwidth(2)
        audio.setframerate(RATE)
        audio.writeframes(both.tobytes())
    return file.getvalue()


async def run(
    settings: Settings,
    account: SarvamAccount,
    sessions: SessionFactory,
    shop: Shop,
    data: Path,
    transport: httpx.AsyncBaseTransport | None = None,
) -> bool:
    """Prints each step. Each needs what the one before it made, so the first failure ends it."""
    voice = TextToSpeech(account, VOICE_MODEL, transport)
    ear = _Listener(account, settings.speech_model, transport)
    models = LanguageModels(
        account,
        Spending(sessions, SpendCaps(MODELS_CAP_PAISE)),
        chat_model=settings.chat_model,
        decision_model=settings.decision_model,
        transport=transport,
    )
    jobs = EvidenceJobs(sessions, models, all_actions(), ITEMS, settings.evidence_threshold)
    check = Check(sessions, shop, data, voice, ear, jobs)
    steps: list[tuple[str, Callable[[], Awaitable[str]]]] = [
        ("Speak a made-up order", check.speak),
        ("Time every word", check.time_words),
        ("Read product, quantity and unit", check.read),
        ("Verify the value", check.verify),
        ("Cut the clip", check.cut_clip),
    ]
    try:
        with acting_for(shop.business_id):
            for number, (name, step) in enumerate(steps, start=1):
                if problem := await _problem(name, step):
                    print(f"FAIL  {name}: {problem}")
                    for later, _ in steps[number:]:
                        print(f"----  {later}: not run")
                    return False
            print(f"All passed. Cost at the listed prices: {await check.paise():.0f} paise.")
            return True
    finally:
        await voice.aclose()
        await ear.aclose()
        await models.aclose()


async def _problem(name: str, step: Callable[[], Awaitable[str]]) -> str | None:
    try:
        print(f"pass  {name}: {await step()}")
    except Failed as failed:
        return str(failed)
    except OutOfCredits as failed:
        if failed.code == "sarvam_402":
            return "Sarvam says that there are no credits left (402). Add some before you try again"
        return f"this check may not spend more on models ({failed.code})"
    except ExternalFailure as failed:
        return failed.code
    return None


def agreed(*, yes: bool) -> bool:
    print(
        "This speaks one made-up order and runs it through the real Sarvam. No call, no message.\n"
        f"It costs about {LIKELY_PAISE} paise, and never more than {MOST_PAISE} paise, plus GST."
    )
    if yes:
        return True
    try:
        return input("Spend it? Type yes: ").strip().lower() == "yes"
    except EOFError:
        return False


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="make smoke-live")
    parser.add_argument("--yes", action="store_true", help="agree to the cost without being asked")
    options = parser.parse_args(arguments)
    if os.environ.get("CI"):
        print("This costs money, so it never runs in CI.")
        return 2
    settings = load_settings()
    if settings.sarvam_api_key is None:
        print("Set SARVAM_API_KEY in .env first.")
        return 2
    if not agreed(yes=options.yes):
        print("Nothing was spent.")
        return 2
    # Without the key and the IDs of the voice agent, nothing here could place a call.
    account = SarvamAccount(settings.sarvam_api_key, SecretStr(""), "", "", "")
    try:
        with temporary_database() as url, TemporaryDirectory() as data:
            command.upgrade(alembic_config(url), "head")
            with DbSession(create_engine(url)) as db, db.begin():
                shop = open_shop(db, add_business(db, may_reach_people=False))
            return 0 if asyncio.run(_run_on(url, settings, account, shop, Path(data))) else 1
    except OperationalError:
        print("The test database does not answer. Start it with `docker compose up -d db`.")
        return 2


async def _run_on(
    url: str, settings: Settings, account: SarvamAccount, shop: Shop, data: Path
) -> bool:
    engine = create_async_engine(url)
    try:
        return await run(settings, account, create_session_factory(engine), shop, data)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
