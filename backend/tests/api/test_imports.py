import csv
import io

import pytest
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import Engine, text

from tests.api.conftest import ENCRYPTION_KEY, Audit, Headers

CONTACTS, PRODUCTS = "/api/v1/contacts", "/api/v1/products"
# Not a real number: Indian mobile numbers are never all the same digit.
PHONE = "9999999999"
CONTACT = {"name": "Asha Stores", "kind": "shop", "phone": PHONE}
CONSENT = {
    "consent_calling": "yes",
    "consent_whatsapp": "yes",
    "consent_date": "2026-12-01",
    "consent_method": "Signed form",
}
SOAP = {"name": "Washing powder 1 kg", "aliases": "", "unit": "packet", "stock": "10"}


def sheet(*rows: dict[str, str]) -> bytes:
    file = io.StringIO()
    writer = csv.DictWriter(file, list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return file.getvalue().encode()


def upload(
    api: TestClient, owner: Headers, url: str, body: bytes, *, dry_run: bool = False
) -> Response:
    response: Response = api.post(
        f"{url}/import",
        params={"dry_run": dry_run},
        headers={**owner, "Content-Type": "text/csv; charset=utf-8"},
        content=body,
    )
    return response


def test_a_phone_number_is_never_stored_or_returned_in_full(
    api: TestClient, owner: Headers, sync_engine: Engine, audit: Audit
) -> None:
    report = upload(api, owner, CONTACTS, b"\xef\xbb\xbf" + sheet(CONTACT | CONSENT))
    assert report.json() == {"dry_run": False, "valid_rows": 1, "errors": []}

    listed = api.get(CONTACTS, headers=owner)
    [contact] = listed.json()["items"]
    assert contact["phone_last4"] == PHONE[-4:]
    assert contact["consents"] == ["ai_call", "whatsapp"]
    assert audit() == [("contact.imported", {"count": 1})]
    with sync_engine.connect() as connection:
        rows = connection.execute(text("SELECT * FROM contacts")).all()
        dump = str(connection.execute(text("SELECT to_jsonb(c)::text FROM contacts c")).all())
    assert PHONE not in listed.text + dump
    assert PHONE.encode() not in b"".join(cell for cell in rows[0] if isinstance(cell, bytes))

    sealed = bytes(rows[0].phone_encrypted)
    nonce, ciphertext, bound_to = sealed[:12], sealed[12:], bytes(rows[0].phone_hash)
    assert AESGCM(ENCRYPTION_KEY).decrypt(nonce, ciphertext, bound_to) == f"+91{PHONE}".encode()
    with pytest.raises(InvalidTag):
        AESGCM(b"w" * 32).decrypt(nonce, ciphertext, bound_to)


@pytest.mark.parametrize("spelling", ["+91 99999 99999", "09999999999", "919999999999"])
def test_one_person_is_one_contact_however_the_number_is_written(
    api: TestClient, owner: Headers, spelling: str
) -> None:
    again = CONTACT | {"phone": spelling}
    in_file = upload(api, owner, CONTACTS, sheet(CONTACT, again)).json()
    assert in_file["errors"] == [{"row": 3, "reason": "repeats row 2"}]
    saved = upload(api, owner, CONTACTS, sheet(again)).json()
    assert saved["errors"] == [{"row": 2, "reason": "is already saved"}]


@pytest.mark.parametrize(("url", "row"), [(CONTACTS, CONTACT), (PRODUCTS, SOAP)])
def test_a_dry_run_reports_the_same_and_saves_nothing(
    api: TestClient, owner: Headers, audit: Audit, url: str, row: dict[str, str]
) -> None:
    trial = upload(api, owner, url, sheet(row, row), dry_run=True).json()
    assert api.get(url, headers=owner).json()["items"] == []
    assert audit() == []
    real = upload(api, owner, url, sheet(row, row)).json()
    assert trial == real | {"dry_run": True}
    assert len(api.get(url, headers=owner).json()["items"]) == 1


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"phone": "12345"}, "phone: must be a 10-digit"),
        ({"phone": "+91 12345 67890"}, "phone: must be a 10-digit"),
        ({"phone": ""}, "phone: is required"),
        ({"kind": "stranger"}, "kind: must be 'new', 'shop'"),
        ({"name": "=HYPERLINK(1)"}, "name: must not start with"),
        ({"name": "Asha\nStores"}, "name: must be a single line"),
        ({"name": "Asha 99999 99999"}, "name: must not contain a phone number"),
        ({"consent_method": "Said yes on +91-9999999999"}, "must not contain a phone number"),
        ({"consent_method": ""}, "consent needs both"),
        ({"consent_date": "20261201"}, "consent_date: must be a date like"),
        ({"consent_date": "2999-01-01"}, "consent_date: must not be in the future"),
        ({"consent_calling": "maybe"}, "consent_calling: must be yes or no"),
    ],
)
def test_a_bad_row_is_explained_and_the_good_ones_are_saved(
    api: TestClient, owner: Headers, change: dict[str, str], reason: str
) -> None:
    other = CONTACT | CONSENT | {"phone": "8888888888"}
    report = upload(api, owner, CONTACTS, sheet(CONTACT | CONSENT | change, other)).json()
    [error] = report["errors"]
    assert (report["valid_rows"], error["row"]) == (1, 2)
    assert reason in error["reason"]
    assert "request" not in error["reason"]
    assert not any(value in error["reason"] for value in change.values() if len(value) > 4)
    assert len(api.get(CONTACTS, headers=owner).json()["items"]) == 1


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("name,kind,phone\nआशा,shop,1".encode("utf-16"), "not UTF-8"),
        (b"name,kind,phone\nAsh\xe9,shop,1", "not UTF-8"),
        (b"", "empty"),
        (b'name,kind,phone\n"open', "unclosed quote"),
        (b"name,kind\nA,shop", "first row must name"),
        (b"name,kind,phone,salary\nA,shop,1,2", "first row must name"),
        (b"name,name,kind,phone\nA,A,shop,1", "first row must name"),
        (b"kind,phone\n" + b"shop,1\n" * 501, "more than 500 rows"),
    ],
)
def test_an_unreadable_file_is_refused_with_a_reason(
    api: TestClient, owner: Headers, body: bytes, reason: str
) -> None:
    response = upload(api, owner, CONTACTS, body)
    assert response.status_code == 422
    assert reason in response.json()["error"]["message"]


def send_rows(
    api: TestClient, owner: Headers, url: str, *rows: dict[str, str], dry_run: bool = False
) -> Response:
    sent = [{"row": number, "values": values} for number, values in enumerate(rows, start=2)]
    response: Response = api.post(
        f"{url}/import/rows", params={"dry_run": dry_run}, headers=owner, json={"rows": sent}
    )
    return response


@pytest.mark.parametrize(
    ("url", "good", "bad"),
    [
        (CONTACTS, CONTACT | CONSENT, {"phone": "12345"}),
        (CONTACTS, CONTACT | CONSENT, {"consent_date": "", "name": "=1+1"}),
        (PRODUCTS, SOAP, {"stock": "-1"}),
    ],
)
def test_rows_follow_the_same_rules_as_a_file(
    api: TestClient, owner: Headers, url: str, good: dict[str, str], bad: dict[str, str]
) -> None:
    rows = (good, good, good | bad)
    from_file = upload(api, owner, url, sheet(*rows), dry_run=True).json()
    trial = send_rows(api, owner, url, *rows, dry_run=True).json()
    assert trial == from_file
    assert (trial["valid_rows"], len(trial["errors"])) == (1, 2)
    assert api.get(url, headers=owner).json()["items"] == []
    assert send_rows(api, owner, url, *rows).json() == trial | {"dry_run": False}
    assert len(api.get(url, headers=owner).json()["items"]) == 1


def test_an_unknown_field_or_too_many_rows_are_refused(api: TestClient, owner: Headers) -> None:
    [error] = send_rows(api, owner, CONTACTS, CONTACT | {"salary": "1"}).json()["errors"]
    assert error["reason"] == "contains an unknown field"
    assert send_rows(api, owner, CONTACTS).status_code == 422
    assert send_rows(api, owner, CONTACTS, *[CONTACT] * 501).status_code == 422


def test_hindi_words_are_understood_but_consent_still_needs_proof(
    api: TestClient, owner: Headers
) -> None:
    hindi = {"kind": "दुकान", "phone": PHONE, "language": "हिंदी", "consent_calling": "हाँ"}
    [error] = send_rows(api, owner, CONTACTS, hindi).json()["errors"]
    assert "consent needs both" in error["reason"]
    proof = {"consent_date": "2026-12-01", "consent_method": "फ़ॉर्म"}
    assert send_rows(api, owner, CONTACTS, hindi | proof).json()["errors"] == []
    [saved] = api.get(CONTACTS, headers=owner).json()["items"]
    assert (saved["kind"], saved["language"], saved["consents"]) == ("shop", "hi-IN", ["ai_call"])


def test_only_csv_is_accepted(api: TestClient, owner: Headers) -> None:
    assert api.post(f"{CONTACTS}/import", headers=owner, json={}).status_code == 415


def test_suppressing_a_contact_outlives_repeats(
    api: TestClient, owner: Headers, manager: Headers, audit: Audit
) -> None:
    upload(api, owner, CONTACTS, sheet(CONTACT))
    [contact] = api.get(CONTACTS, headers=manager).json()["items"]
    assert contact["is_suppressed"] is False
    for _ in range(2):
        url = f"{CONTACTS}/{contact['id']}/suppress"
        assert api.post(url, headers=manager).status_code == 204
    assert api.get(CONTACTS, headers=manager).json()["items"][0]["is_suppressed"] is True
    assert [action for action, _ in audit()].count("contact.suppressed") == 1


def test_opening_stock_is_a_ledger_entry(api: TestClient, owner: Headers) -> None:
    upload(api, owner, PRODUCTS, sheet(SOAP, SOAP | {"name": "Soap bar", "stock": "0"}))
    products = {item["name"]: item for item in api.get(PRODUCTS, headers=owner).json()["items"]}
    assert {name: item["available"] for name, item in products.items()} == {
        SOAP["name"]: 10,
        "Soap bar": 0,
    }
    url = f"{PRODUCTS}/{products[SOAP['name']]['id']}/movements"
    [movement] = api.get(url, headers=owner).json()["items"]
    assert (movement["change"], movement["reason"]) == (10, "opening_stock")


def test_product_names_and_aliases_never_overlap(api: TestClient, owner: Headers) -> None:
    upload(api, owner, PRODUCTS, sheet(SOAP | {"aliases": "वॉशिंग पाउडर; Surf"}))
    clashes = [
        SOAP | {"name": "washing-powder  1 KG"},
        SOAP | {"name": "surf"},
        SOAP | {"name": "Other", "aliases": "वॉशिंग पाउडर"},
        SOAP | {"name": "Another", "stock": "-1"},
    ]
    report = upload(api, owner, PRODUCTS, sheet(*clashes)).json()
    assert [error["row"] for error in report["errors"]] == [2, 3, 4, 5]


def test_long_lists_come_in_pages(api: TestClient, owner: Headers) -> None:
    names = {f"Product {number}" for number in range(5)}
    upload(api, owner, PRODUCTS, sheet(*(SOAP | {"name": name} for name in names)))
    seen: list[str] = []
    params: dict[str, str | int] = {"limit": 2}
    while True:
        page = api.get(PRODUCTS, headers=owner, params=params).json()
        seen += [item["name"] for item in page["items"]]
        if page["next_before"] is None:
            break
        params["before"] = page["next_before"]
    assert sorted(seen) == sorted(names)
