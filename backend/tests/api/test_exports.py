"""Excel files to download: safe to open, no full phone number, and never cut in silence."""

import asyncio
import io
import threading
from collections.abc import Callable
from datetime import datetime, timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.calls import repository
from app.calls.models import CallState, Speaker
from app.contacts.models import Consent, ConsentPurpose, Suppression
from app.core import spreadsheets
from app.evidence.models import ValueEvidence, ValueStatus
from app.playbooks.files import read_playbooks
from app.playbooks.models import Playbook, PlaybookVersion
from tests.api.conftest import DATA, ORIGIN, Audit, Headers
from tests.db.world import NOW, contact, new_call, new_utterance, new_value, save

Download = Callable[..., Worksheet]
PHONE = "9999999999"


@pytest.fixture
def download(api: TestClient, manager: Headers) -> Download:
    def get(path: str, **query: object) -> Worksheet:
        response = api.get(f"/api/v1/{path}/export.xlsx", headers=manager, params=query)
        assert response.status_code == 200, response.text
        assert response.headers["content-type"] == spreadsheets.XLSX
        assert f'filename="anueron-{path}-' in response.headers["content-disposition"]
        assert response.headers["cache-control"] == "no-store"
        return load_workbook(io.BytesIO(response.content)).active

    return get


@pytest.fixture
def version(db: DbSession) -> UUID:
    playbook = save(db, Playbook(key="visits", name="Visits")).id
    return save(db, PlaybookVersion(playbook_id=playbook, version=1, spec={})).id


def rows(sheet: Worksheet) -> list[tuple[object, ...]]:
    return list(sheet.iter_rows(min_row=3, values_only=True))


@pytest.mark.parametrize("text", ["=1+1", "+1", "-1", "@SUM(A1)", "\t=1+1", "#N/A", "आशा"])
def test_text_from_people_is_never_a_formula(db: DbSession, download: Download, text: str) -> None:
    save(db, contact(name=text))
    db.commit()
    cell = download("contacts")["A3"]
    assert cell.data_type == "s"
    assert cell.value == (text if text in ("#N/A", "आशा") else f"'{text}")


def test_contacts_are_exported_without_their_numbers(
    db: DbSession, download: Download, audit: Audit
) -> None:
    asha = save(db, contact(name="Asha", phone_last4="0101"))
    gupta = save(db, contact(name="Gupta", phone_last4="0102", language="hi-IN"))
    agreed = {"purpose": ConsentPurpose.AI_CALL, "method": "form", "granted_at": NOW}
    save(db, Consent(contact_id=asha.id, **agreed))
    save(db, Suppression(phone_hash=gupta.phone_hash, method="staff"))
    db.commit()
    sheet = download("contacts")
    assert "never written in full" in str(sheet["A1"].value)
    assert "NOT COMPLETE" not in str(sheet["A1"].value)
    assert rows(sheet) == [
        ("Gupta", "Shop", "hi-IN", "0102", "No", "No", "Yes"),
        ("Asha", "Shop", None, "0101", "Yes", "No", "No"),
    ]
    assert len(rows(download("contacts", q="asha"))) == 1
    assert len(rows(download("contacts", is_suppressed=True))) == 1
    assert [row[0] for row in rows(download("contacts", id=[str(asha.id)]))] == ["Asha"]
    assert rows(download("contacts", id=[str(asha.id)], q="gupta")) == []
    assert audit()[0] == ("contact.exported", {"count": 2})


def test_calls_follow_the_list_filters(db: DbSession, download: Download, version: UUID) -> None:
    asha = save(db, contact(name="Asha")).id
    done = new_call(
        version, contact_id=asha, playbook_spec={"name": "Visits"}, cost_paise=350, started_at=NOW
    )
    done.ended_at = NOW.replace(minute=31, second=5)
    first = save(db, done).id
    save(db, new_call(version, playbook_spec={"name": "Visits"}, state=CallState.NOT_REACHED))
    db.commit()
    assert len(rows(download("calls"))) == 2
    [row] = rows(download("calls", state="completed"))
    assert row == (
        *("Asha", datetime(2026, 12, 25, 12), "Visits", "Inbound", "Phone", "Completed"),
        *(65, 3.5, "Open the call"),
    )
    chosen = download("calls", id=[str(first)])
    assert str(chosen["A1"].value).startswith("Simulated respondents.")
    assert len(rows(chosen)) == 1
    assert chosen["I3"].hyperlink.target == f"{ORIGIN}/calls/{first}"


def test_a_cut_export_says_so(
    db: DbSession, download: Download, version: UUID, monkeypatch: pytest.MonkeyPatch
) -> None:
    for module in (spreadsheets, repository):
        monkeypatch.setattr(module, "MAX_EXPORTED", 2)
    for _ in range(3):
        save(db, new_call(version))
    db.commit()
    sheet = download("calls")
    assert len(rows(sheet)) == 2
    assert "NOT COMPLETE: only the newest 2" in str(sheet["A1"].value)


def test_results_carry_their_label_status_and_evidence(
    db: DbSession, download: Download, version: UUID
) -> None:
    [playbook] = read_playbooks(DATA).values()
    spec = playbook.model_dump(mode="json", by_alias=True)
    first, second, *_ = [field["key"] for field in spec["fields"]]
    call = save(db, new_call(version, playbook_spec=spec)).id
    said = new_utterance(call, speaker=Speaker.CONTACT, text=f"=Asha, {PHONE}")
    heard = save(db, said).id
    value = save(db, new_value(call, field_key=first, value=f"=Asha {PHONE}"))
    save(db, ValueEvidence(field_value_id=value.id, utterance_id=heard, call_id=call, quote="x"))
    value.confirmed_by_utterance_id = heard
    value.status = ValueStatus.VERIFIED
    unclear = {"name": "Soap", "quantity": 2, "unit": "box", "item_id": None, "item": None}
    save(db, new_value(call, field_key=second, value=unclear, review_reason="unclear"))
    save(db, new_call(version, playbook_spec=spec, state=CallState.QUEUED))
    db.commit()
    sheet = download("results")
    assert str(sheet["A1"].value).startswith("Simulated respondents.")
    answered, open_one = rows(sheet)
    assert {answered[0], open_one[0]} == {"Simulated respondents"}
    assert answered[7] == "Verified"
    assert str(answered[6]).startswith("'=Asha")
    assert (open_one[6], open_one[7]) == ("Soap × 2 box ?", "Needs review")
    assert PHONE not in str(answered)
    assert sheet["K3"].hyperlink.target == f"{ORIGIN}/calls/{call}?line={heard}"
    assert sheet["K4"].hyperlink.target == f"{ORIGIN}/calls/{call}"


def test_an_address_never_leaves_in_a_file(
    db: DbSession, download: Download, version: UUID
) -> None:
    """Not even in the words behind another answer."""
    [playbook] = read_playbooks(DATA).values()
    spec = playbook.model_dump(mode="json", by_alias=True)
    asked = {"key": "deliver_to", "type": "address", "ask": "Where should it go?"}
    first = spec["fields"][0]["key"]
    call = save(db, new_call(version, playbook_spec=spec | {"fields": [*spec["fields"], asked]})).id
    said = new_utterance(call, speaker=Speaker.CONTACT, text="Asha, House 12, Neem Lane")
    heard = save(db, said).id
    for key, value in ((first, "Asha"), ("deliver_to", "House 12, Neem Lane")):
        saved = save(db, new_value(call, field_key=key, value=value))
        save(db, ValueEvidence(field_value_id=saved.id, utterance_id=heard, call_id=call))
    db.commit()
    shown = str(rows(download("results")))
    assert "Asha" in shown
    assert "Where should it go?" in shown
    assert "Neem" not in shown


def test_a_button_can_send_the_dashboards_filters(
    db: DbSession, download: Download, version: UUID, audit: Audit
) -> None:
    [playbook] = read_playbooks(DATA).values()
    spec = playbook.model_dump(mode="json", by_alias=True)
    for ago in (0, 1, 9):
        save(db, new_call(version, playbook_spec=spec, started_at=NOW - timedelta(days=ago)))
    db.commit()
    days = {"from": "2026-12-19", "to": "2026-12-25"}
    book = db.scalars(select(Playbook.id)).one()
    assert len(rows(download("results", **days, playbook=str(book), direction="inbound"))) == 2
    empty = download("results", **days, direction="outbound")
    assert rows(empty) == []
    assert str(empty["A1"].value).startswith("Simulated respondents.")
    assert audit() == [("result.exported", {"count": 2}), ("result.exported", {"count": 0})]


@pytest.mark.parametrize("query", [{"id": "x"}, {"limit": 5}, {"state": "gone"}])
def test_an_odd_export_is_refused(api: TestClient, manager: Headers, query: dict[str, str]) -> None:
    response = api.get("/api/v1/calls/export.xlsx", headers=manager, params=query)
    assert response.status_code == 422


def test_only_two_files_are_built_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    running, most = 0, 0
    lock, both = threading.Lock(), threading.Barrier(2)

    def build(*_: object) -> bytes:
        nonlocal running, most
        with lock:
            running += 1
            most = max(most, running)
        both.wait(timeout=5)  # Only a second one lets the first go on.
        with lock:
            running -= 1
        return b"file"

    monkeypatch.setattr(spreadsheets, "_write", build)
    monkeypatch.setattr(spreadsheets, "_at_once", asyncio.Semaphore(2))
    export = spreadsheets.Export("x", "About.", [], [], is_cut=False)

    async def ask_for_six() -> list[bytes]:
        answers = await asyncio.gather(*(spreadsheets.download(export) for _ in range(6)))
        return [bytes(each.body) for each in answers]

    assert asyncio.run(ask_for_six()) == [b"file"] * 6
    assert most == 2
