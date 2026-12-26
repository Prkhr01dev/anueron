import pytest

from app.assistant.figures import Fact, fill, problems_in
from app.assistant.phones import PhoneBook


@pytest.mark.parametrize(
    "text",
    [
        "Which playbook do you mean?",
        "एक सवाल: किसे कॉल करना है?",
        "Main kya kar sakta hoon? Bata do.",
        "What do you want to do?",
        "{{r1.count}} orders came in.",
        "First line.\nSecond line.",
        "Send it to [P1].",
    ],
)
def test_plain_sentences_are_allowed(text: str) -> None:
    assert problems_in(text, {"r1.count"}) == []


@pytest.mark.parametrize(
    "text",
    [
        "5 orders",
        "५ ऑर्डर",
        "पाँच ऑर्डर",
        "paanch order",
        "Five orders",
        "Two orders",
        "½ of them",
        "Ⅳ orders",
        "{{r2.count}}",
        "{{r1.count",
        "{r1.count}",
        "I've approved it.",
        "I have just sent the message.",
        "Your order has been approved.",
        "मैंने मंज़ूर कर दिया है।",
        "Maine sab ko bhej diya.",
        "See https://example.test",
        "Hidden \u200b mark",
        "  ",
        "x" * 1201,
    ],
)
def test_numbers_claims_and_loose_placeholders_are_refused(text: str) -> None:
    assert problems_in(text, {"r1.count"})


def test_a_value_that_looks_like_a_placeholder_is_not_filled() -> None:
    facts = {"a": Fact("A", "{{b}}", 1), "b": Fact("B", "secret", 1)}
    assert fill("{{a}} and {{ b }}", facts) == "{{b}} and secret"


@pytest.mark.parametrize("number", ["98765 43210", "+91-98765-43210", "९८७६५४३२१०"])
def test_a_phone_number_is_hidden_and_comes_back_unchanged(number: str) -> None:
    book = PhoneBook()
    hidden = book.hide(f"Call {number}, or {number}.")
    assert number not in hidden
    assert hidden.count("[P1]") == 2
    assert book.restore(hidden) == f"Call {number}, or {number}."
    assert book.restore("[P9]") == "[P9]"
