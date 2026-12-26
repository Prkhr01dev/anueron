"""Protections every request gets, whatever the route."""

from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.middleware import MAX_BODY_BYTES, SECURITY_HEADERS
from app.main import create_app
from tests.api.conftest import Headers

PLAYBOOKS = "/api/v1/playbooks"


@pytest.mark.parametrize("origin", ["https://evil.test", "null", ""])
def test_forged_origin_is_refused(api: TestClient, owner: Headers, origin: str) -> None:
    response = api.post(PLAYBOOKS, headers={**owner, "Origin": origin}, json={})
    assert response.status_code == 403


def test_a_cookie_without_an_origin_is_refused(api: TestClient, owner: Headers) -> None:
    del api.headers["Origin"]
    assert api.post(PLAYBOOKS, headers=owner, json={}).status_code == 403
    assert api.post(PLAYBOOKS, json={}).status_code == 401


@pytest.mark.parametrize("chunked", [False, True])
def test_oversized_body_is_refused(api: TestClient, owner: Headers, chunked: bool) -> None:
    def chunks() -> Iterator[bytes]:
        for _ in range(3):
            yield b" " * (MAX_BODY_BYTES // 2)

    content = chunks() if chunked else b" " * (MAX_BODY_BYTES + 1)
    response = api.post(PLAYBOOKS, headers=owner, content=content)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_entity_too_large"


def test_unexpected_error_is_reported_without_details(
    app: FastAPI, api: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    @app.get("/broken")
    def broken() -> None:
        raise RuntimeError("phone 98xxxxxx10")

    response = api.get("/broken")
    assert response.status_code == 500
    error = response.json()["error"]
    assert set(error) == {"code", "message", "request_id"}
    assert "98xxxxxx10" not in response.text + caplog.text
    assert f"http.failed request_id={error['request_id']}" in caplog.text


@pytest.mark.parametrize(("path", "status"), [("/nope", 404), ("/docs", 404), (PLAYBOOKS, 401)])
def test_errors_share_one_shape_and_the_security_headers(
    api: TestClient, path: str, status: int
) -> None:
    response = api.get(path)
    assert response.status_code == status
    assert response.json()["error"]["request_id"] == response.headers["X-Request-ID"]
    assert (
        SECURITY_HEADERS.items()
        <= {name: response.headers.get(name) for name in SECURITY_HEADERS}.items()
    )


def test_invalid_input_is_explained_but_not_repeated(api: TestClient, owner: Headers) -> None:
    body = {"key": "SECRET VALUE", "leaked_field": 1, "fields": [{"type": "leaked_tag"}]}
    response = api.post(PLAYBOOKS, headers=owner, json=body)
    assert response.status_code == 422
    message = response.json()["error"]["message"]
    assert "goal: is required" in message
    assert "unknown field" in message
    assert "SECRET" not in message and "leaked" not in message


def test_a_long_search_is_refused_in_plain_words(api: TestClient, owner: Headers) -> None:
    response = api.get("/api/v1/contacts", headers=owner, params={"q": "x" * 101})
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "q: must have at most 100 characters"


def test_no_answer_of_the_api_is_kept_on_the_way(api: TestClient, owner: Headers) -> None:
    """A cache between us and people could hand one person's answer to the next."""
    for path in ("/api/v1/session", "/api/v1/calls", "/api/v1/health", "/api/v1/nothing"):
        assert api.get(path, headers=owner).headers["Cache-Control"] == "no-store"


def test_calls_may_be_opened_at_another_address_and_nothing_else(settings: Settings) -> None:
    elsewhere = settings.model_copy(update={"call_origin": "https://calls.anueron.test"})
    with TestClient(create_app(elsewhere), base_url=settings.app_origin) as api:
        policy = api.get("/api/v1/health").headers["Content-Security-Policy"]
    assert policy.endswith("; connect-src 'self' wss://calls.anueron.test")
    assert policy.startswith("default-src 'self'; base-uri 'none'")
