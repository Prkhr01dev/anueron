from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.middleware import SECURITY_HEADERS
from app.main import create_app
from tests.api.conftest import ORIGIN


@pytest.fixture
def web(settings: Settings, tmp_path: Path) -> TestClient:
    built = tmp_path / "web"
    (built / "assets").mkdir(parents=True)
    (built / "index.html").write_text("<title>Anueron</title>")
    (built / "assets" / "app-1a2b.js").write_text("start()")
    (tmp_path / "secret.txt").write_text("private")
    return TestClient(create_app(settings), base_url=ORIGIN)


@pytest.mark.parametrize("path", ["/", "/calls", "/calls/1", "/sign-up", "/reset-password"])
def test_every_screen_gets_the_page(web: TestClient, path: str) -> None:
    response = web.get(path)
    assert (response.status_code, response.text) == (200, "<title>Anueron</title>")
    assert response.headers["Cache-Control"] == "no-cache"
    policy = "Content-Security-Policy"
    assert response.headers[policy] == SECURITY_HEADERS[policy]


def test_assets_are_kept_by_the_browser(web: TestClient) -> None:
    response = web.get("/assets/app-1a2b.js")
    assert response.text == "start()"
    assert "immutable" in response.headers["Cache-Control"]


@pytest.mark.parametrize(
    "path",
    [
        "/assets/old.js",
        "/assets/old",
        "/api/v1/nope",
        "/api",
        "/..%2fsecret.txt",
        "/%2e%2e/secret.txt",
    ],
)
def test_anything_else_is_not_found(web: TestClient, path: str) -> None:
    response = web.get(path)
    assert response.status_code == 404
    assert response.json()["error"]["code"]


def test_the_api_still_answers_first(web: TestClient) -> None:
    assert web.get("/api/v1/session").status_code == 401
    assert web.post("/calls").status_code == 405
