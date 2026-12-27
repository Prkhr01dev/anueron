import asyncio

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session as DbSession

from app.commerce import catalogue as product_catalogue
from app.commerce.models import StockMovement, StockReason
from app.core.text import comparable
from tests.api.conftest import VOICE_TOKEN, Headers
from tests.db.world import product, save, user

LOOKUP = "/api/v1/voice/products/lookup"
AGENT = {"Authorization": f"Bearer {VOICE_TOKEN}"}


@pytest.fixture
def catalogue(sync_engine: Engine) -> None:
    with DbSession(sync_engine) as session, session.begin():
        owner = save(session, user()).id
        small = save(session, product(name="Washing powder 1 kg", aliases=["वॉशिंग पाउडर"]))
        save(session, product(name="Washing powder 5 kg"))
        opening = StockMovement(
            product_id=small.id, change=73, reason=StockReason.OPENING_STOCK, imported_by=owner
        )
        save(session, opening)


@pytest.mark.usefixtures("catalogue")
@pytest.mark.parametrize(
    ("spoken", "matches"),
    [
        ("WASHING-POWDER 1 KG", ["Washing powder 1 kg"]),
        ("वॉशिंग पाउडर", ["Washing powder 1 kg"]),
        ("powder washing", ["Washing powder 1 kg", "Washing powder 5 kg"]),
        ("shampoo", []),
        ("...", []),
    ],
)
def test_products_are_found_by_what_was_said(
    api: TestClient, spoken: str, matches: list[str]
) -> None:
    [result] = api.post(LOOKUP, headers=AGENT, json={"names": [spoken]}).json()
    assert [match["name"] for match in result["matches"]] == matches


@pytest.mark.parametrize(
    ("spoken", "matches"),
    [
        ("steel katoris", ["Steel katori"]),
        ("katoris", ["Steel katori"]),
        ("blankets", ["Blanket double"]),
        ("double blankets", ["Blanket double"]),
        ("कटोरियाँ", ["Steel katori"]),
        ("कटोरियों", ["Steel katori"]),
        ("कंबल", ["Blanket double"]),
        ("कंबलों", ["Blanket double"]),
        ("lunch boxes", ["Lunch box red", "Lunch box blue"]),
        ("belts", []),
        ("AC", []),
        ("एसी", []),
        ("तौलिए", []),
        # Another script is for the reading of the call, which can check the choice of the model.
        ("स्टील कटोरी", []),
    ],
)
def test_several_of_a_thing_are_the_same_thing(
    api: TestClient, sync_engine: Engine, spoken: str, matches: list[str]
) -> None:
    with DbSession(sync_engine) as session, session.begin():
        save(session, product(name="Steel katori", aliases=["katori", "steel katouri", "कटोरी"]))
        save(session, product(name="Blanket double", aliases=["blanket", "kambal", "कंबल"]))
        for colour in ("red", "blue"):
            save(session, product(name=f"Lunch box {colour}"))
    [result] = api.post(LOOKUP, headers=AGENT, json={"names": [spoken]}).json()
    assert sorted(match["name"] for match in result["matches"]) == sorted(matches)


@pytest.mark.usefixtures("catalogue")
def test_a_caller_learns_only_whether_it_is_in_stock(api: TestClient) -> None:
    response = api.post(LOOKUP, headers=AGENT, json={"names": ["washing powder"]})
    assert response.json()[0]["matches"] == [
        {"name": "Washing powder 1 kg", "unit": "packet", "price": None, "in_stock": True},
        {"name": "Washing powder 5 kg", "unit": "packet", "price": None, "in_stock": False},
    ]
    assert "73" not in response.text


@pytest.mark.usefixtures("catalogue")
def test_more_names_do_not_read_the_catalogue_again(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A caller waits for the answer, and so does everyone else while the server prepares names."""
    prepared: list[tuple[str, bool]] = []

    def watched(text: str) -> str:
        prepared.append((text, _in_event_loop()))
        return comparable(text)

    monkeypatch.setattr(product_catalogue, "comparable", watched)
    spoken = ["powder", "shampoo", "washing powder 5 kg"]
    results = api.post(LOOKUP, headers=AGENT, json={"names": spoken}).json()
    assert [len(result["matches"]) for result in results] == [2, 0, 1]
    names = ["Washing powder 1 kg", "वॉशिंग पाउडर", "Washing powder 5 kg"]
    assert sorted(prepared) == sorted((text, False) for text in [*spoken, *names])


def _in_event_loop() -> bool:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return False
    return True


@pytest.mark.parametrize(
    "authorization", ["", "Bearer", "Bearer wrong", f"Basic {VOICE_TOKEN}", VOICE_TOKEN]
)
def test_a_bad_token_is_refused(api: TestClient, authorization: str) -> None:
    headers = {"Authorization": authorization}
    assert api.post(LOOKUP, headers=headers, json={"names": ["a"]}).status_code == 401


def test_a_signed_in_owner_is_not_the_voice_agent(api: TestClient, owner: Headers) -> None:
    assert api.post(LOOKUP, headers=owner, json={"names": ["a"]}).status_code == 401


def test_without_a_configured_token_nobody_gets_in(app: FastAPI, api: TestClient) -> None:
    app.state.settings = app.state.settings.model_copy(update={"voice_tool_token": None})
    for headers in (AGENT, {"Authorization": "Bearer "}, {"Authorization": "Bearer None"}):
        assert api.post(LOOKUP, headers=headers, json={"names": ["a"]}).status_code == 401


def test_lookups_are_limited(api: TestClient) -> None:
    def look_up(headers: dict[str, str]) -> int:
        return int(api.post(LOOKUP, headers=headers, json={"names": ["a"]}).status_code)

    # Strangers are turned away before they can use up the agent's allowance.
    assert {look_up({}) for _ in range(121)} == {401}
    assert [look_up(AGENT) for _ in range(121)] == [200] * 120 + [429]
    # A new call still gets its opening. No line is set up here, hence the 404.
    start = api.post("/api/v1/voice/on-start", headers=AGENT, json={})
    assert start.status_code == 404


@pytest.mark.parametrize("names", [[], ["a"] * 11, [""], ["a" * 201]])
def test_the_request_size_is_limited(api: TestClient, names: list[str]) -> None:
    assert api.post(LOOKUP, headers=AGENT, json={"names": names}).status_code == 422
