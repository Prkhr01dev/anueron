"""The checks without a model. Each wrong value here must end with a person, never verified."""

from collections.abc import Sequence
from datetime import date
from pathlib import Path
from uuid import UUID

import pytest

from app.calls.models import Speaker, Utterance
from app.core.ids import new_id
from app.evidence.checks import Exchange, find_problem, was_taken_off
from app.evidence.clips import MAX_CLIP_MS, clip_ranges
from app.evidence.models import ReviewReason as Reason
from app.evidence.repository import Passage
from app.playbooks.spec import DateField, LineItemsField, NumberField, PlaybookField, TextField

BACKEND = Path(__file__).parents[1]
CALLED_ON = date(2026, 12, 25)
ITEMS = LineItemsField(key="items", ask="What?", type="line_items", max_quantity=100)
SCORE = NumberField(key="score", ask="How clean?", type="number", min=1, max=5)
WHEN = DateField(key="when", ask="When?", type="date", within_days=30)
COMPLAINT = TextField(key="complaint", ask="Unhappy?", type="text", max_length=40)


def said(*lines: str) -> list[Utterance]:
    """ "A: ..." is the agent and "C: ..." the contact."""
    speakers = {"A": Speaker.AGENT, "C": Speaker.CONTACT}
    return [
        Utterance(id=new_id(), seq=seq, speaker=speakers[line[0]], text=line[3:])
        for seq, line in enumerate(lines)
    ]


def item(name: str, quantity: float | None, unit: str | None = None) -> dict[str, object]:
    return {"name": name, "quantity": quantity, "unit": unit}


def problem(
    asked: PlaybookField,
    value: object,
    lines: Sequence[Utterance],
    cited: Sequence[int],
    *,
    elsewhere: Sequence[int] = (),
    quotes: dict[int, str] | None = None,
) -> Reason | None:
    texts = {lines[at].id: (quotes or {}).get(at, lines[at].text) for at in cited}
    others: set[UUID] = {lines[at].id for at in elsewhere}
    return find_problem(asked, value, Exchange(lines, texts, {*texts, *others}), CALLED_ON)


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        ("दस पैकेट", None),
        ("वॉशिंग पाउडर", None),
        ("वॉशिंग पाउडर!\nदस पैकेट", None),
        ("बारह पैकेट", Reason.QUOTE_NOT_FOUND),
        ("दस पैके", Reason.QUOTE_NOT_FOUND),
        ("दस पैकेट\nबारह", Reason.QUOTE_NOT_FOUND),
        ("", Reason.QUOTE_NOT_FOUND),
    ],
)
def test_a_quote_must_be_in_its_line(quote: str, expected: Reason | None) -> None:
    lines = said("C: वॉशिंग पाउडर दस पैकेट भेज दो")
    value = item("वॉशिंग पाउडर", 10, "पैकेट")
    assert problem(ITEMS, value, lines, [0], quotes={0: quote}) is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (item("सर्फ", 10, "पैकेट"), None),
        (item("सर्फ", 2, "पैकेट"), Reason.NOT_HEARD),
        (item("सर्फ", 11, "पैकेट"), Reason.NOT_HEARD),
        (item("साबुन", 10, "पैकेट"), Reason.NOT_HEARD),
        (item("Surf", 10, "पैकेट"), Reason.NOT_HEARD),
        (item("सर्फ", 10, "कार्टन"), Reason.NOT_HEARD),
        (item("सर्फ", 0), Reason.NOT_ALLOWED),
        (item("सर्फ", -10), Reason.NOT_ALLOWED),
        (item("सर्फ", 1.5), Reason.NOT_ALLOWED),
        (item("सर्फ", 101), Reason.NOT_ALLOWED),
        (item("सर्फ", None), Reason.NOT_ALLOWED),
    ],
)
def test_every_part_of_a_line_must_have_been_said(value: object, expected: Reason | None) -> None:
    assert problem(ITEMS, value, said("C: सर्फ दस पैकेट भेज दो"), [0]) is expected


def test_only_the_agent_saying_it_is_not_enough() -> None:
    lines = said("A: तो आपने 10 सर्फ मंगवाए हैं", "C: भाव क्या है?")
    assert problem(ITEMS, item("सर्फ", 10), lines, [0]) is Reason.CONTACT_NOT_HEARD
    assert problem(ITEMS, item("सर्फ", 10), lines, [0, 1]) is Reason.NOT_HEARD


@pytest.mark.parametrize("yes", ["हाँ", "हम्म", "जी, सही है", "Yes, correct.", "हाँ, 10"])
def test_yes_to_a_read_back_is_evidence(yes: str) -> None:
    lines = said("A: तो आपने 10 सर्फ मंगवाए हैं, ठीक है?", f"C: {yes}")
    assert problem(ITEMS, item("सर्फ", 10), lines, [0, 1]) is None


@pytest.mark.parametrize("no", ["नहीं", "जी नहीं", "हाँ, लेकिन 12", "हाँ, 12", "ठीक है, गलत है", "कल"])
def test_any_other_reply_is_not(no: str) -> None:
    lines = said("A: तो आपने 10 सर्फ मंगवाए हैं, ठीक है?", f"C: {no}")
    assert problem(ITEMS, item("सर्फ", 10), lines, [0, 1]) is Reason.NOT_HEARD


def test_a_missing_yes_is_not_replaced_by_the_next_one() -> None:
    """The real "yes" was lost, and this one answers another question."""
    lines = said("A: तो आपने 10 सर्फ मंगवाए हैं", "A: क्या कल चाहिए?", "C: हाँ")
    assert problem(ITEMS, item("सर्फ", 10), lines, [0, 2]) is Reason.NOT_HEARD


def test_a_read_back_in_two_parts_can_be_confirmed() -> None:
    lines = said("A: तो आपने 10 सर्फ", "A: और 5 साबुन मंगवाए हैं", "C: हाँ")
    for value in (item("सर्फ", 10), item("साबुन", 5)):
        assert problem(ITEMS, value, lines, [0, 1, 2]) is None


@pytest.mark.parametrize("quantity", [10, 12])
@pytest.mark.parametrize(
    "lines",
    [
        ["C: सर्फ 10 packets... no, make it 12"],
        ["C: सर्फ दस पैकेट", "A: ठीक है", "C: नहीं, बारह कर दो"],
        ["C: surf das packet", "C: nahi, barah"],
    ],
)
def test_the_last_quantity_wins(lines: list[str], quantity: int) -> None:
    exchange = said(*lines)
    cited = [at for at, line in enumerate(lines) if line.startswith("C")]
    name = "surf" if "surf" in lines[0] else "सर्फ"
    unit = "पैकेट" if "पैकेट" in lines[0] else "packet"
    expected = None if quantity == 12 else Reason.CHANGED_LATER
    assert problem(ITEMS, item(name, quantity, unit), exchange, cited) is expected


@pytest.mark.parametrize("unit", [None, "पीस"])
@pytest.mark.parametrize(
    "lines",
    [
        ["C: 10 साड़ी चाहिए"],
        ["C: can I get 10 साड़ी"],
        ["C: 10 साड़ी, नहीं 12, नहीं 10 साड़ी"],
        ["A: कितनी साड़ी?", "C: साड़ी दस"],
        ["C: इस बार 10 साड़ी और 5 किलो चीनी"],
        # The agent uses the unit of the shop, and the reply says more than yes.
        ["C: 10 साड़ी", "A: दस पीस साड़ी, लिख लिया। और कुछ?", "C: हाँ, 5 चादर"],
        ["C: 10 साड़ी", "A: एक बार दोहरा दूँ, दस पीस साड़ी।", "C: जी"],
    ],
)
def test_a_count_without_a_unit_means_pieces(lines: list[str], unit: str | None) -> None:
    cited = [next(at for at, line in enumerate(lines) if "C" in line[0])]
    assert problem(ITEMS, item("साड़ी", 10, unit), said(*lines), cited) is None


@pytest.mark.parametrize("unit", [None, "पीस"])
@pytest.mark.parametrize(
    ("lines", "quantity"),
    [
        (["C: 10 पैकेट साड़ी"], 10),
        (["C: साड़ी 10, पैकेट में"], 10),
        (["C: 10 साड़ी", "C: पैकेट"], 10),
        (["A: कितने पैकेट चाहिए?", "C: साड़ी 10"], 10),
        (["C: साड़ी 10", "A: दस पैकेट साड़ी, और कुछ?", "C: बस"], 10),
        (["C: साड़ी पाँच दर्जन"], 60),
        (["C: दस-बारह साड़ी"], 10),
        (["C: 10 या 12 साड़ी"], 12),
        (["C: साड़ी दस पैकेट नहीं, बारह"], 12),
        (["C: साड़ी", "A: कितनी?", "C: दस पैकेट", "C: नहीं, बारह कर दो"], 12),
    ],
)
def test_a_sign_of_another_unit_is_for_a_person(
    lines: list[str], quantity: int, unit: str | None
) -> None:
    cited = [at for at, line in enumerate(lines) if line[0] == "C"]
    found = problem(ITEMS, item("साड़ी", quantity, unit), said(*lines), cited)
    assert found is Reason.UNIT_UNCLEAR


@pytest.mark.parametrize(
    ("heard", "name", "unit"),
    [
        ("साड़ी 5पीस", "साड़ी", "पीस"),
        ("5साड़ी", "साड़ी", None),
        ("साड़ियाँ पाँच पीसेस", "साड़ी", "पीस"),
        ("साड़ी 5 पैकेट", "साड़ी", "packet"),
    ],
)
def test_the_same_word_written_otherwise_was_said(heard: str, name: str, unit: str | None) -> None:
    assert problem(ITEMS, item(name, 5, unit), said(f"C: {heard}"), [0]) is None


def test_the_cited_words_must_name_the_product() -> None:
    lines = said("C: साड़ी चाहिए", "A: कितनी?", "C: 5 पीस")
    assert problem(ITEMS, item("साड़ी", 5, "पीस"), lines, [2]) is Reason.NOT_HEARD
    assert problem(ITEMS, item("साड़ी", 5, "पीस"), lines, [0, 2]) is None


def dozens(quantity: float, factor: int | None = 12) -> dict[str, object]:
    return item("सर्फ", quantity, "दर्जन") | {"factor": factor}


def test_a_dozen_is_heard_as_twelve() -> None:
    lines = said("C: सर्फ दो दर्जन")
    assert problem(ITEMS, dozens(2), lines, [0]) is None
    assert problem(ITEMS, dozens(1.5), said("C: सर्फ डेढ़ दर्जन"), [0]) is None
    assert problem(ITEMS, dozens(3), lines, [0]) is Reason.NOT_HEARD
    # Sold by the dozen, so nothing is converted.
    assert problem(ITEMS, dozens(2, factor=1), lines, [0]) is None
    corrected = said("C: सर्फ दो दर्जन", "C: नहीं, तीन दर्जन")
    assert problem(ITEMS, dozens(2), corrected, [0, 1]) is Reason.CHANGED_LATER
    assert problem(ITEMS, dozens(3), corrected, [0, 1]) is None


def test_a_limit_holds_for_what_would_be_ordered() -> None:
    assert problem(ITEMS, dozens(9), said("C: सर्फ नौ दर्जन"), [0]) is Reason.NOT_ALLOWED


def test_an_amount_beyond_any_number_goes_to_a_person() -> None:
    """It used to stop the check of the whole call."""
    huge = item("सर्फ", 1e308, "दर्जन") | {"factor": 12}
    assert problem(ITEMS, huge, said("C: सर्फ दस दर्जन"), [0]) is Reason.NOT_ALLOWED


@pytest.mark.parametrize("heard", ["ढाई मीटर", "two and a half मीटर", "2.5 मीटर"])
@pytest.mark.parametrize("quantity", [2, 2.5, 3])
def test_a_part_is_never_rounded(heard: str, quantity: float) -> None:
    assert problem(ITEMS, item("सर्फ", quantity, "मीटर"), said(f"C: सर्फ {heard}"), [0])


def test_two_corrections_leave_only_the_last() -> None:
    lines = said("C: सर्फ 10, no 12, no 15")
    found = [problem(ITEMS, item("सर्फ", number), lines, [0]) for number in (10, 12, 15)]
    assert found == [Reason.CHANGED_LATER, Reason.CHANGED_LATER, None]


def test_a_correction_that_nothing_cites_is_noticed() -> None:
    lines = said("C: सर्फ दस पैकेट", "C: साबुन पाँच", "C: नहीं, छह")
    surf, soap = item("सर्फ", 10, "पैकेट"), item("साबुन", 6)
    assert problem(ITEMS, surf, lines, [0]) is Reason.CHANGED_LATER
    assert problem(ITEMS, surf, lines, [0], elsewhere=[1, 2]) is None
    assert problem(ITEMS, soap, lines, [1, 2]) is None


@pytest.mark.parametrize(
    "correction", ["शर्ट नहीं, सर्फ", "no shirt, surf", "शर्ट को हटा दो", "cancel the shirt"]
)
def test_a_refused_item_does_not_stay(correction: str) -> None:
    lines = said("C: शर्ट shirt 10", f"C: {correction}")
    name = "shirt" if "shirt" in correction else "शर्ट"
    assert problem(ITEMS, item(name, 10), lines, [0], elsewhere=[1]) is Reason.CHANGED_LATER


@pytest.mark.parametrize(
    "reply",
    [
        "A: जी। चीनी हटा दी और पता बदल दिया है।",
        "A: ठीक है, चीनी हटाई।",
        "A: जी, चीनी निकाल दी।",
        "A: Okay, I have removed the चीनी.",
    ],
)
def test_what_the_agent_took_off_does_not_stay(reply: str) -> None:
    # The transcript has another word in the contact's own line.
    lines = said("C: चीनी दस किलो", "A: लिख लिया।", "C: सीढ़ी नहीं चाहिए", reply)
    assert problem(ITEMS, item("चीनी", 10, "किलो"), lines, [0]) is Reason.CHANGED_LATER


@pytest.mark.parametrize(
    "reply",
    [
        "A: साबुन हटा दिया। चीनी दस किलो।",
        "A: चीनी, साबुन हटा दिया।",
        "A: चीनी अभी स्टॉक में नहीं है।",
        "A: जी, वह हटा दिया।",
    ],
)
def test_taking_off_another_thing_changes_nothing(reply: str) -> None:
    lines = said("C: चीनी दस किलो", "C: साबुन नहीं चाहिए", reply)
    assert problem(ITEMS, item("चीनी", 10, "किलो"), lines, [0]) is None


@pytest.mark.parametrize(
    ("name", "after", "expected"),
    [
        ("चीनी", ["A: जी। चीनी हटा दी और पता बदल दिया। सही है?", "C: जी।", "C: सही है"], True),
        ("चीनी", ["A: चीनी हटा दूँ?", "C: हाँ"], True),
        ("blanket", ["A: Okay, I have removed the blankets.", "C: Yes"], True),
        # Without a clear yes right after it, a person decides.
        ("चीनी", ["A: चीनी हटा दी।"], False),
        ("चीनी", ["A: चीनी हटा दी।", "A: और कुछ?", "C: हाँ"], False),
        ("चीनी", ["A: चीनी हटा दी।", "C: नहीं नहीं, क्यों हटाई"], False),
        ("चीनी", ["A: चीनी हटा दी।", "C: हाँ, पाँच कर दो"], False),
        # It was named again.
        ("चीनी", ["A: चीनी हटा दी।", "C: हाँ", "C: चीनी भी भेज देना"], False),
        ("चीनी", ["A: चीनी हटा दी।", "C: हाँ", "A: तो दस किलो चीनी। सही है?", "C: हाँ"], False),
        ("चीनी", ["A: चीनी हटाकर पाँच किलो चीनी लिख दी।", "C: हाँ"], False),
        # Something else was taken off, or nothing.
        ("चीनी", ["A: साबुन हटा दिया, चीनी दस किलो।", "C: हाँ"], False),
        ("चीनी", ["A: साबुन हटा दिया चीनी दस किलो", "C: हाँ"], False),
        ("चीनी", ["A: चीनी साबुन हटा दिया", "C: हाँ"], False),
        ("चीनी", ["A: चीनी हटाई नहीं है।", "C: ठीक है"], False),
        ("चीनी", ["A: चीनी निकाल दी।", "C: जी"], False),
        ("चीनी", ["A: चीनी हम नहीं रखते।", "C: ठीक है"], False),
    ],
)
def test_only_what_both_agreed_to_take_off_is_left_out(
    name: str, after: list[str], expected: bool
) -> None:
    lines = said(f"C: {name} दस किलो", "A: लिख लिया।", *after)
    assert was_taken_off(name, [name, "साबुन"], lines, {lines[0].id}) is expected


def test_a_name_that_fits_two_lines_takes_off_neither() -> None:
    lines = said("C: सिल्क साड़ी दस, साड़ी पाँच", "A: साड़ी हटा दी।", "C: हाँ")
    names = ["सिल्क साड़ी", "साड़ी"]
    assert not any(was_taken_off(name, names, lines, {lines[0].id}) for name in names)


def test_what_was_taken_off_before_it_was_asked_for_stays() -> None:
    lines = said("A: पिछली बार की चीनी हटा दी।", "C: चीनी दस किलो")
    assert problem(ITEMS, item("चीनी", 10, "किलो"), lines, [1]) is None


def test_the_corrected_item_does_stay() -> None:
    lines = said("A: 10 शर्ट?", "C: शर्ट नहीं, सर्फ. दस पैकेट")
    assert problem(ITEMS, item("सर्फ", 10, "पैकेट"), lines, [1]) is None


@pytest.mark.parametrize(
    ("value", "reply", "expected"),
    [
        (4, "चार", None),
        (4, "4 out of 5", None),
        (5, "बहुत अच्छा", Reason.NOT_HEARD),
        (7, "seven", Reason.NOT_ALLOWED),
        ("4", "4", Reason.NOT_ALLOWED),
    ],
)
def test_a_number_must_be_said_and_allowed(
    value: object, reply: str, expected: Reason | None
) -> None:
    assert problem(SCORE, value, said("A: 1 से 5 में?", f"C: {reply}"), [1]) is expected


def test_a_date_must_be_said_and_allowed() -> None:
    lines = said("C: कल")
    assert problem(WHEN, "2026-12-26", lines, [0]) is None
    assert problem(WHEN, "2026-12-27", lines, [0]) is Reason.NOT_HEARD
    assert problem(WHEN, "2026-12-24", lines, [0]) is Reason.NOT_ALLOWED


def test_text_is_the_contacts_own_words() -> None:
    lines = said("C: इसकी खुशबू बहुत तेज़ है")
    assert problem(COMPLAINT, "खुशबू बहुत तेज़ है", lines, [0]) is None
    assert problem(COMPLAINT, "The smell is too strong", lines, [0]) is Reason.NOT_HEARD
    assert problem(COMPLAINT, "खुशबू " * 20, lines, [0]) is Reason.NOT_ALLOWED


def passage(start_ms: int, end_ms: int, text: str = "दस", quote: str = "दस") -> Passage:
    return Passage(new_id(), text, quote, start_ms, end_ms)


def test_a_clip_holds_only_what_was_cited() -> None:
    parts = [passage(9000, 10_000), passage(2000, 3000), passage(3100, 4000)]
    assert clip_ranges(parts, 60_000) == [(1500, 4500), (8500, 10_500)]


def test_a_clip_is_never_the_whole_recording() -> None:
    assert clip_ranges([passage(0, 4000)], 4000) == []


def test_a_long_speech_is_cut_near_the_quote() -> None:
    text = "क " * 90 + "दस पैकेट " + "क " * 10
    [(start, end)] = clip_ranges([passage(0, 60_000, text, "दस पैकेट")], 90_000)
    assert end - start <= 13_000
    assert start < 52_000 < end


def test_a_clip_keeps_the_last_words_when_there_are_too_many() -> None:
    ranges = clip_ranges([passage(at, at + 11_000) for at in range(0, 60_000, 12_000)], 90_000)
    assert sum(end - start for start, end in ranges) == MAX_CLIP_MS
    assert ranges[-1][1] == 59_500


def test_evidence_does_not_know_any_business() -> None:
    """Products are matched by a function that `app.registry` supplies."""
    for package in ("evidence", "sarvam"):
        for file in (BACKEND / "app" / package).glob("*.py"):
            assert "app.commerce" not in file.read_text(encoding="utf-8"), file.name
