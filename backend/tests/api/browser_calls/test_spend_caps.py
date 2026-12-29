"""A business, a day and the whole deployment each have a cap, and all of them hold."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session as DbSession

from app.calls.ending import MAX_COST_PAISE
from app.calls.models import Call, CallState
from app.core import quotas
from app.core.config import Settings
from app.sarvam.models import UsageEvent
from tests.api.browser_calls.steps import CALLS, Json
from tests.api.conftest import Headers
from tests.db.world import add_business, build_other_business, save, session_for, user


@pytest.fixture
def stranger(db: DbSession) -> Headers:
    """The owner of a business that has nothing yet."""
    add_business(db)
    owner = save(db, user()).id
    save(db, session_for(owner))
    db.commit()
    return {"Cookie": f"anueron_session={owner}"}


@pytest.fixture
def theirs(api: TestClient, stranger: Headers, spec: Json) -> Json:
    created = api.post("/api/v1/playbooks", json=spec, headers=stranger).json()
    return {"playbook_id": created["id"], "version": 1}


def cap(app: FastAPI, settings: Settings, **caps: int) -> None:
    app.state.settings = settings.model_copy(update=caps)


def refusal(api: TestClient, playbook: Json, headers: Headers) -> str | None:
    response = api.post(CALLS, json=playbook, headers=headers)
    if response.status_code == 201:
        return None
    assert response.status_code == 409
    message: str = response.json()["error"]["message"]
    return message


def test_one_business_at_its_cap_does_not_stop_another(
    api: TestClient,
    app: FastAPI,
    settings: Settings,
    db: DbSession,
    owner: Headers,
    manager: Headers,
    playbook: Json,
    stranger: Headers,
    theirs: Json,
) -> None:
    cap(app, settings, business_spend_cap_paise=2 * MAX_COST_PAISE - 1)
    assert refusal(api, playbook, owner) is None
    assert "your business may spend" in str(refusal(api, playbook, manager))
    assert refusal(api, theirs, stranger) is None


def test_the_day_has_a_cap_over_all_businesses(
    api: TestClient,
    app: FastAPI,
    settings: Settings,
    db: DbSession,
    owner: Headers,
    playbook: Json,
    stranger: Headers,
    theirs: Json,
) -> None:
    cap(app, settings, daily_spend_cap_paise=2 * MAX_COST_PAISE - 1)
    assert refusal(api, playbook, owner) is None
    message = refusal(api, theirs, stranger)
    assert "today" in str(message)
    # Tomorrow it starts again from nothing.
    yesterday = datetime.now(UTC) - timedelta(days=1)
    db.execute(update(Call).values(created_at=yesterday))
    db.commit()
    # A call that still waits may begin today, so its cost is kept free today.
    assert "today" in str(refusal(api, theirs, stranger))
    db.execute(update(Call).values(state=CallState.COMPLETED, started_at=yesterday))
    db.commit()
    assert refusal(api, theirs, stranger) is None


def test_model_requests_count_towards_every_cap(
    api: TestClient,
    app: FastAPI,
    settings: Settings,
    db: DbSession,
    owner: Headers,
    playbook: Json,
) -> None:
    build_other_business(db)
    save(db, UsageEvent(model="test", prompt_version="v1", cost_paise=60_000))
    db.commit()
    assert "spending limit of this service" in str(refusal(api, playbook, owner))


def test_two_businesses_cannot_pass_the_deployments_cap_together(
    api: TestClient,
    app: FastAPI,
    settings: Settings,
    owner: Headers,
    playbook: Json,
    stranger: Headers,
    theirs: Json,
) -> None:
    cap(app, settings, spend_cap_paise=2 * MAX_COST_PAISE - 1)
    with ThreadPoolExecutor() as pool:
        answers = pool.map(
            lambda who: api.post(CALLS, json=who[0], headers=who[1]).status_code,
            [(playbook, owner), (theirs, stranger)],
        )
        assert sorted(answers) == [201, 409]


def test_calls_that_never_connect_still_fill_up_a_business(
    api: TestClient, owner: Headers, playbook: Json, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(quotas.MAX_ROWS, "calls", 2)
    # Each new one cancels the one before, so none of them costs anything.
    answers = [refusal(api, playbook, owner) for _ in range(3)]
    assert answers[:2] == [None, None]
    assert "at most 2 calls" in str(answers[2])
