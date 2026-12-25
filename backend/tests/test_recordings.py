import io
import stat
import wave
from pathlib import Path

import pytest

from app.calls.models import Speaker
from app.calls.recording import duration_of, replacing, split_channels
from app.calls.transcript import Spoken, conversation
from app.core.external import ExternalFailure
from app.sarvam.speech import Word
from tests.fake_sarvam import stereo

CONTACT, AGENT = Speaker.CONTACT, Speaker.AGENT


def test_a_stereo_recording_is_measured() -> None:
    assert duration_of(io.BytesIO(stereo(1500))) == 1500


@pytest.mark.parametrize(
    ("content", "error"),
    [
        (b"", "recording_not_wav"),
        (b"ID3" + bytes(500), "recording_not_wav"),
        (stereo()[:16] + b"\xff\xff\xff\x7f" + stereo()[20:], "recording_not_wav"),
        (stereo(channels=1), "recording_not_stereo_16_bit"),
        (stereo(width=1), "recording_not_stereo_16_bit"),
        (stereo(0), "recording_incomplete"),
        (stereo()[:-100], "recording_incomplete"),
        (stereo(15 * 60 * 1000 + 100), "recording_too_long"),
    ],
    ids=["empty", "mp3", "bad header", "mono", "8-bit", "silent", "cut", "long"],
)
def test_anything_else_is_refused(content: bytes, error: str) -> None:
    with pytest.raises(ExternalFailure) as refused:
        duration_of(io.BytesIO(content))
    assert refused.value.code == error


def test_each_speaker_gets_their_own_file(tmp_path: Path) -> None:
    both, left, right = (tmp_path / name for name in ("both.wav", "left.wav", "right.wav"))
    with wave.open(str(both), "wb") as audio:
        audio.setparams((2, 2, 11025, 0, "NONE", ""))
        audio.writeframes(b"\x01\x00\x09\x00" * 100)
    split_channels(both, left, right)
    for path, sample in ((left, b"\x01\x00"), (right, b"\x09\x00")):
        with wave.open(str(path)) as mono:
            assert (mono.getnchannels(), mono.getframerate()) == (1, 11025)
            assert mono.readframes(200) == sample * 100


def test_a_saved_file_is_private_and_a_failed_one_leaves_nothing(tmp_path: Path) -> None:
    path = tmp_path / "recordings" / "call.wav"
    with replacing(path) as file:
        file.write(b"first")
        assert not path.exists()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    with pytest.raises(OSError, match="disk"), replacing(path) as file:
        file.write(b"second")
        raise OSError("disk")
    assert [each.name for each in path.parent.iterdir()] == ["call.wav"]
    assert path.read_bytes() == b"first"


def said(text: str, start: float | None = None, end: float | None = None) -> Word:
    return Word(text=text, start=start, end=end)


def test_a_new_utterance_starts_only_after_a_pause_over_700_ms() -> None:
    words = [said("दस", 0, 0.5), said("पैकेट", 1.2, 1.5), said("नहीं", 2.201, 2.5)]
    assert conversation({CONTACT: words}, 9000) == [
        Spoken(CONTACT, "दस पैकेट", 0, 1500),
        Spoken(CONTACT, "नहीं", 2201, 2500),
    ]


def test_overlapping_speakers_stay_apart_and_in_order() -> None:
    agent = [said("How", 0, 0.3), said("many?", 0.4, 2)]
    contact = [said("Ten", 1, 1.4), said("Yes", 5, 5.2)]
    assert conversation({CONTACT: contact, AGENT: agent}, 9000) == [
        Spoken(AGENT, "How many?", 0, 2000),
        Spoken(CONTACT, "Ten", 1000, 1400),
        Spoken(CONTACT, "Yes", 5000, 5200),
    ]


def test_words_without_a_time_are_kept() -> None:
    mixed = [said("um"), said("ten", 1, 1.2), said("packets"), said("now", 4, 4.1)]
    assert conversation({CONTACT: mixed, AGENT: [said("ठीक")]}, 9000) == [
        Spoken(AGENT, "ठीक", 0, 9000),
        Spoken(CONTACT, "um ten packets", 1000, 1200),
        Spoken(CONTACT, "now", 4000, 4100),
    ]


def test_silence_has_no_utterances() -> None:
    assert conversation({CONTACT: [], AGENT: []}, 9000) == []


def test_a_time_after_the_end_is_moved_to_the_end() -> None:
    [spoken] = conversation({CONTACT: [said("दस", 1, 1e300)]}, 2000)
    assert (spoken.start_ms, spoken.end_ms) == (1000, 2000)
