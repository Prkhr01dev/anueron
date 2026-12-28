"""The names people give their columns, in English, Hindi and Hinglish."""

from collections.abc import Mapping
from dataclasses import dataclass

from app.core.text import comparable
from app.files.schemas import FileKind


@dataclass(frozen=True)
class Field:
    names: tuple[str, ...]
    """The likeliest first: it wins when two columns fit."""
    meaning: str | None = None
    """What the model is told. Without it the model may not suggest this field."""


# The model never suggests a consent column: consent is recorded, not inferred (SECURITY C1).
FIELDS: Mapping[FileKind, Mapping[str, Field]] = {
    FileKind.CONTACTS: {
        "phone": Field(
            (
                *("phone", "phone number", "phone no", "mobile", "mobile number", "mobile no"),
                *("mob no", "mob", "contact number", "contact no", "whatsapp number"),
                *("whatsapp no", "number", "मोबाइल नंबर", "मोबाइल", "फ़ोन नंबर", "फ़ोन"),
                *("फोन नंबर", "फोन", "मोबाइल नम्बर", "नंबर", "नम्बर"),
            ),
            "phone number",
        ),
        "name": Field(
            (
                *("name", "shop name", "store name", "customer name", "contact name"),
                *("dealer name", "party name", "firm name", "contact person", "party"),
                *("dukan ka naam", "dukaan ka naam", "grahak ka naam", "naam"),
                *("दुकान का नाम", "ग्राहक का नाम", "नाम"),
            ),
            "name of the person or shop",
        ),
        "kind": Field(
            (
                *("kind", "type", "contact type", "customer type", "category"),
                *("prakar", "प्रकार", "श्रेणी"),
            ),
            "whether the contact is a shop, a dealer, a customer or an owner",
        ),
        "language": Field(
            ("language", "preferred language", "bhasha", "भाषा"), "language the contact speaks"
        ),
        "consent_calling": Field(
            (
                "consent calling",
                "ai call consent",
                "consent for ai calls",
                "ai calls",
                "agreed to ai calls",
            )
        ),
        # Not "whatsapp" alone: that column mostly holds a number.
        "consent_whatsapp": Field(("consent whatsapp", "whatsapp consent", "agreed to whatsapp")),
        "consent_date": Field(("consent date", "date of consent", "सहमति की तारीख")),
        "consent_method": Field(("consent method", "how consent was given", "सहमति का तरीका")),
    },
    FileKind.PRODUCTS: {
        "name": Field(
            (
                *("name", "product name", "product", "item name", "item", "particulars"),
                *("saman ka naam", "saman", "samaan", "maal", "naam"),
                *("सामान का नाम", "सामान", "उत्पाद", "प्रोडक्ट", "नाम"),
            ),
            "name of the product",
        ),
        "aliases": Field(
            (
                *("aliases", "alias", "other names", "other name", "also called"),
                *("dusra naam", "दूसरा नाम", "अन्य नाम"),
            ),
            "other names of the same product",
        ),
        "unit": Field(
            ("unit", "units", "uom", "इकाई", "यूनिट"), "what is counted, such as packet or box"
        ),
        "stock": Field(
            (
                *("stock", "opening stock", "stock in hand", "in stock", "qty", "quantity"),
                *("available", "matra", "maatra", "मात्रा", "स्टॉक", "संख्या"),
            ),
            "how many are in stock now",
        ),
        # Not "mrp" or "cost": the agent says this price to callers.
        "price": Field(
            (
                *("price", "selling price", "sale price", "price per unit", "unit price", "rate"),
                *("daam", "dam", "keemat", "bhav", "दाम", "कीमत", "भाव", "रेट"),
            ),
            "the price a customer pays for one unit, not the cost to the shop and not the MRP",
        ),
    },
}

_RANKS: Mapping[FileKind, Mapping[str, tuple[str, int]]] = {
    kind: {
        comparable(name): (field, rank)
        for field, each in fields.items()
        for rank, name in enumerate(each.names)
    }
    for kind, fields in FIELDS.items()
}


def field_named(kind: FileKind, column: str) -> tuple[str, int] | None:
    """The field that a column name stands for, and how likely it is. The lowest is best."""
    return _RANKS[kind].get(comparable(column))
