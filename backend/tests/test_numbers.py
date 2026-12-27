import random
from datetime import date

import pytest

from app.calls.models import Speaker, Utterance
from app.core.ids import new_id
from app.core.roles import Role
from app.core.text import comparable
from app.evidence.dates import date_was_said
from app.evidence.extraction import call_data
from app.evidence.numbers import in_words, numbers_in, words_of
from app.evidence.phones import mask_lines, without_phone_numbers
from app.evidence.privacy import shown_to
from app.evidence.schemas import Quote

FRIDAY = date(2026, 12, 25)


@pytest.mark.parametrize(
    ("said", "numbers"),
    [
        ("अठारह", {18}),
        ("18", {18}),
        ("१८", {18}),
        ("eighteen", {18}),
        ("साढ़े सात", {7.5}),
        ("डेढ़", {1.5}),
        ("डेढ़ सौ", {150}),
        ("सवा सौ", {125}),
        ("पौने दो सौ", {175}),
        ("साढ़े तीन सौ", {350}),
        ("एक सौ बीस पैकेट", {120}),
        ("दो हज़ार पाँच सौ पच्चीस", {2525}),
        ("two lakh fifty thousand", {250_000}),
        ("one hundred and twenty five", {125}),
        ("1,00,000", {100_000}),
        ("5 सौ", {500}),
        ("10kg", {10}),
        ("डेढ़ दर्जन", {18}),
        ("pachas packet", {50}),
        ("दस, बारह", {10, 12}),
        ("दस बारह", {10, 12}),
        ("two thousand, five", {2000, 5}),
        ("10 packets... no, make it 12", {10, 12}),
        ("कुछ पैकेट", set()),
        ("two and a half metres", {2.5}),
        ("दो और आधा मीटर", {2.5}),
        ("2 and a quarter", {2.25}),
        ("two point five metres", {2.5}),
        ("2 पॉइंट 5 मीटर", {2.5}),
        ("two and a half dozen", {30}),
        ("two and a towel", {2}),
        ("दो और पाँच", {2, 5}),
        ("the point is five", {5}),
        ("½ किलो", {0.5}),
        ("3½ किलो, 2 ¼", {3.5, 2.25}),
        ("1,000½", {1000, 0.5}),
        ("⅓ किलो", set()),
        ("10\u200d पैकेट", {10}),
        ("10\u200dपैकेट \u093c बारह", {10, 12}),
    ],
)
def test_numbers_are_heard_as_people_say_them(said: str, numbers: set[float]) -> None:
    assert numbers_in(said) == numbers


@pytest.mark.parametrize(
    ("said", "numbers"),
    [
        ("दस पैकेट भेज दो", {10}),
        ("das packet bhej do", {10}),
        ("What do you want?", set()),
        ("दो पैकेट", {2}),
        ("do packet", {2}),
        ("दो", {2}),
    ],
)
def test_the_word_for_give_is_not_two(said: str, numbers: set[float]) -> None:
    assert numbers_in(said) == numbers


@pytest.mark.parametrize(
    "number",
    [
        "00000 00000",
        "+91-00000-00000",
        "शून्य एक दो तीन चार पाँच छह सात आठ नौ",
        "०००००००००००",
        "00000, 00000",
        "(000) 000-0000",
        "000.000.0000",
        "00000/00000",
        "00000,00000",
        "0,0,0,0,0,0,0,0,0,0",
        "00000\u200d 00000",
        "00000 और 00000",
        "नौ आठ सात, छह पाँच चार, तीन दो एक शून्य",
        "नौ. आठ. सात. छह। पाँच। चार/ तीन/ दो/ एक/ शून्य",
        "नौ, डबल आठ, सात, triple six, पाँच, चार, तीन",
        "nine eight oh, seven six oh, five four three two",
        "ninety eight, seventy six, fifty four, thirty two, eleven",
        "98, 76, 54, 32, 11",
        "987, 654, 3211",
        "10, 98765, 43211",
    ],
)
def test_a_phone_number_is_hidden(number: str) -> None:
    hidden = without_phone_numbers(f"मेरा नंबर {number} है")
    assert hidden.replace("+", "").replace("(", "") == "मेरा नंबर [number removed] है"


@pytest.mark.parametrize(
    "said",
    [
        "ठीक है। तो आपने 10 शर्ट बैग्स और 5 सोप मंगवाए हैं, कुल 1,00,000",
        "10, 20, 30, 40, 50",
        "10 20 30 40 50",
        "दस, बीस, तीस, चालीस, पचास",
        "100, 200, 300",
        "100,200,300",
        "700, 800, 1500",
        "12, 15, 18, 20, 24, 36",
        "125, 250 और 375",
        "98765 पैकेट, 43210 डिब्बे",
        "98765",
        "₹1500, ₹2500, ₹3500",
        "10:05, 11:15, 12:30",
        "25/12/2026, 28/12/2026",
        "सर्फ 10, साबुन 20, शैम्पू 300, तेल 4000",
    ],
)
def test_quantities_are_not_hidden(said: str) -> None:
    assert without_phone_numbers(said) == said


@pytest.mark.parametrize(
    ("said", "day"),
    [
        ("आज ही", 25),
        ("कल भेज देना", 26),
        ("parso", 27),
        ("the day after tomorrow", 27),
        ("Monday please", 28),
        ("शुक्रवार को", 25),
        ("28 तारीख", 28),
        ("अट्ठाईस दिसंबर", 28),
        ("on the 28th", 28),
        ("तीन दिन में", 28),
    ],
)
def test_a_date_is_recognised(said: str, day: int) -> None:
    assert date_was_said(date(2026, 12, day), said, FRIDAY)


@pytest.mark.parametrize(
    ("said", "claimed"),
    [
        ("कल", date(2026, 12, 27)),
        ("the day after tomorrow", date(2026, 12, 26)),
        ("जल्दी चाहिए", date(2026, 12, 26)),
        ("28 तारीख", date(2027, 2, 28)),
        ("28 January", date(2026, 12, 28)),
        ("Monday", date(2027, 1, 4)),
        ("28 दिन", date(2026, 12, 28)),
    ],
)
def test_an_invented_date_is_not(said: str, claimed: date) -> None:
    assert not date_was_said(claimed, said, FRIDAY)


def test_a_day_that_has_passed_means_next_month() -> None:
    assert date_was_said(date(2027, 1, 5), "5 तारीख", FRIDAY)
    assert date_was_said(date(2027, 1, 31), "31st", date(2027, 1, 31))


def test_a_number_over_several_lines_is_hidden_from_the_model() -> None:
    said = [
        (Speaker.CONTACT, "नंबर है 98765"),
        (Speaker.CONTACT, "43211, ठीक?"),
        (Speaker.AGENT, "10"),
        (Speaker.CONTACT, "20"),
    ]
    lines = [
        Utterance(id=new_id(), seq=seq, speaker=speaker, text=text)
        for seq, (speaker, text) in enumerate(said)
    ]
    transcript = call_data(lines, FRIDAY)["transcript"]
    assert isinstance(transcript, list)
    texts = [line["text"] for line in transcript]
    assert texts == ["नंबर है [number removed]", "[number removed], ठीक?", "10", "20"]


def test_quantities_on_several_lines_are_not_hidden() -> None:
    lines = ["10", "20", "300", "4000"]
    assert mask_lines(lines) == lines


def test_only_demo_visitors_get_numbers_hidden() -> None:
    texts = ["98765", "43211"]
    quotes = [
        Quote(utterance_id=new_id(), speaker=Speaker.CONTACT, text=text, start_ms=0, end_ms=1)
        for text in texts
    ]
    item_id = "12345678-1234-4234-8234-123456789012"
    value = {"name": "call 00000 00000", "item_id": item_id, "more": ["00000, 00000", 10, None]}
    assert shown_to(Role.MANAGER, value, quotes) == (value, quotes)
    hidden, shown = shown_to(Role.DEMO, value, quotes)
    mark = "[number removed]"
    assert hidden == {"name": f"call {mark}", "item_id": item_id, "more": [mark, 10, None]}
    assert [quote.text for quote in shown] == [mark, mark]


def test_no_text_can_stop_a_job() -> None:
    """Speech recognition may write anything, and an error here would lose the call."""
    chance = random.Random(7)  # noqa: S311
    ranges = [(0, 0x17F), (0x900, 0x97F), (0x300, 0x36F), (0x2000, 0x2BFF), (0xFF00, 0xFFEF)]
    known = ["दस", "सौ", "साढ़े", "double", "ninety", "oh", "और", "98765", "½", "\u200d", "\n", ","]
    for _ in range(20_000):
        text = "".join(
            chance.choice(known) if chance.random() < 0.4 else chr(chance.randint(*part))
            for part in chance.choices(ranges, k=chance.randint(0, 12))
        )
        assert all(words_of(text)), ascii(text)
        numbers_in(text)
        comparable(text)
        date_was_said(FRIDAY, text, FRIDAY)
        assert len(mask_lines(text.split("\n"))) == text.count("\n") + 1
    numbers_in("9" * 5000)
    without_phone_numbers("9 " * 5000)


def test_a_number_in_words_is_heard_as_the_same_number() -> None:
    for number in (*range(1, 2_000), 9_999, 10_050, 99_999, 100_000, 125_075, 1_000_000):
        assert numbers_in(in_words(number)) == {number}
    assert in_words(180) == "एक सौ अस्सी"
    assert in_words(1250) == "एक हज़ार दो सौ पचास"
    assert in_words(1_000_000) == "दस लाख"


@pytest.mark.parametrize("number", [-1, 10_000_000])
def test_a_number_without_words_is_refused(number: int) -> None:
    with pytest.raises(ValueError, match="below one crore"):
        in_words(number)
