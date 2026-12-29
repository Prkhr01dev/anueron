"""The accuracy page's data. Every measured call here is made up and never leaves the test."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import REPO_ROOT
from app.evaluation.schemas import OF_CALLS, OF_SOME_CALLS, Metric
from tests.api.conftest import Headers

Json = dict[str, Any]
PATH = "/api/v1/accuracy"


def _result(metric: Metric, *, is_met: bool = True) -> Json:
    if metric is Metric.EVIDENCE:
        return {"metric": metric, "measured": None, "is_met": None, "reason": "0 of 9 clips"}
    return {"metric": metric, "measured": f"synthetic {metric}", "is_met": is_met}


def saved_results() -> Json:
    some = [_result(metric) for metric in OF_SOME_CALLS]
    return {
        "commit": "0" * 40,
        "has_uncommitted_changes": False,
        "made": 2,
        "listed": 3,
        "planned": 20,
        "versions": [{"model": "synthetic-model", "prompt": "synthetic.v1"}],
        "changed_cards": ["order-02"],
        "results": [_result(metric, is_met=metric is not Metric.COVERAGE) for metric in OF_CALLS],
        "playbooks": [{"playbook": "order-desk", "results": some}],
        "errors": ["order-02, items: synthetic error"],
        "tuning": {"made": 1, "listed": 1, "results": some, "errors": ["synthetic tuning error"]},
    }


@pytest.fixture
def folder(app: FastAPI, tmp_path: Path) -> Path:
    """The committed consultant files alone, as they are in the image."""
    folder = tmp_path / "eval"
    folder.mkdir()
    for path in (REPO_ROOT / "eval").glob("consultant*.json"):
        (folder / path.name).write_bytes(path.read_bytes())
    app.state.settings = app.state.settings.model_copy(update={"eval_dir": folder})
    return folder


@pytest.fixture
def shown(api: TestClient, manager: Headers) -> Callable[[], Json]:
    def get() -> Json:
        response = api.get(PATH, headers=manager)
        assert response.status_code == 200, response.text
        body: Json = response.json()
        return body

    return get


def of_calls(body: Json) -> list[Json]:
    return [each for each in body["metrics"] if each["title"] != "Consultant accuracy"]


@pytest.mark.usefixtures("folder")
def test_before_the_calls_only_the_consultant_is_measured(shown: Callable[[], Json]) -> None:
    body = shown()
    assert [(each["title"], each["target"]) for each in body["metrics"]] == [
        ("Order line accuracy", "≥ 95%"),
        ("Coverage", "≥ 80%"),
        ("False values", "0"),
        ("Evidence accuracy", "≥ 95%"),
        ("Unapproved changes", "0"),
        ("Consultant accuracy", "≥ 18 of 20"),
        ("Processing time, median", "≤ 2 min"),
    ]
    assert {(each["measured"], each["is_met"]) for each in of_calls(body)} == {(None, None)}
    assert (body["calls"], body["is_calls_file_broken"]) == (None, False)
    # As committed: every round with its failures, newest first.
    rounds = [(each["number"], each["measured"]["right"]) for each in body["rounds"]]
    assert rounds == [(3, 18), (2, 15), (1, 17)]
    assert [error["id"] for error in body["rounds"][0]["measured"]["errors"]] == ["c58", "c59"]
    [consultant] = [each for each in body["metrics"] if each not in of_calls(body)]
    assert (consultant["measured"], consultant["is_met"]) == ("18 of 20", True)


def test_a_full_file_is_shown_with_its_failures(folder: Path, shown: Callable[[], Json]) -> None:
    (folder / "report.json").write_text(json.dumps(saved_results()))
    body = shown()
    by_title = {each["title"]: each for each in body["metrics"]}
    assert by_title["Order line accuracy"]["measured"] == "synthetic order_lines"
    assert by_title["Coverage"]["is_met"] is False
    assert by_title["Evidence accuracy"]["measured"] is None
    assert by_title["Evidence accuracy"]["reason"] == "0 of 9 clips"
    assert body["calls"]["errors"] == ["order-02, items: synthetic error"]
    # Never mixed with the held-out ones.
    assert body["calls"]["tuning"]["errors"] == ["synthetic tuning error"]


@pytest.mark.parametrize(
    "content",
    [
        "{",
        "{}",
        json.dumps(saved_results() | {"results": saved_results()["results"][1:]}),
        json.dumps(saved_results() | {"results": saved_results()["results"][::-1]}),
        json.dumps(saved_results() | {"made": 0}),
        json.dumps(saved_results() | {"phone": "unexpected"}),
    ],
)
def test_a_broken_file_is_not_called_unmeasured(
    folder: Path, shown: Callable[[], Json], content: str
) -> None:
    (folder / "report.json").write_text(content)
    body = shown()
    assert (body["calls"], body["is_calls_file_broken"]) == (None, True)
    assert {each["reason"] for each in of_calls(body)} == {"the saved results cannot be read"}
    assert body["rounds"][0]["measured"]["right"] == 18


def test_without_the_folder_nothing_is_claimed(
    folder: Path, shown: Callable[[], Json], app: FastAPI
) -> None:
    app.state.settings = app.state.settings.model_copy(update={"eval_dir": folder / "none"})
    body = shown()
    assert {each["measured"] for each in body["metrics"]} == {None}
    assert {each["measured"] is None for each in body["rounds"]} == {True}


def test_the_image_gets_the_results_and_nothing_private() -> None:
    """The calls' IDs and the persona cards stay out of the image."""
    named = (REPO_ROOT / ".dockerignore").read_text().splitlines()
    assert [line for line in named if "eval" in line] == [
        "!eval/consultant*.json",
        "!eval/report.json",
    ]
    assert "COPY eval /app/eval" in (REPO_ROOT / "Dockerfile").read_text().splitlines()
