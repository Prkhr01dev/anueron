import pytest
from pydantic import TypeAdapter, ValidationError

from app.core.money import Rupees, in_rupees

READ: TypeAdapter[int] = TypeAdapter(Rupees)


@pytest.mark.parametrize(
    ("written", "paise"),
    [
        ("450", 45_000),
        ("450.50", 45_050),
        ("450.5", 45_050),
        ("₹450", 45_000),
        ("₹ 450", 45_000),
        ("Rs. 450", 45_000),
        ("1,250", 125_000),
        ("1,25,000", 12_500_000),
        (" 0.05 ", 5),
        ("1000000", 100_000_000),
    ],
)
def test_rupees_are_read_exactly(written: str, paise: int) -> None:
    assert READ.validate_python(written) == paise


@pytest.mark.parametrize(
    "written",
    [
        *("0", "0.00", "-5", "₹-5", "free", "450 per piece", "45O", "4 50", "450.505", "1,25"),
        *("1000000.01", "", "NaN", "1e3", "=450", "४५०", "450-500"),
    ],
)
def test_anything_else_is_refused(written: str) -> None:
    with pytest.raises(ValidationError, match="must be"):
        READ.validate_python(written)


def test_a_price_is_written_for_a_voice() -> None:
    assert [in_rupees(paise) for paise in (45_000, 45_050, 5, 125_000)] == [
        "₹450",
        "₹450.50",
        "₹0.05",
        "₹1250",
    ]
