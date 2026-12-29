from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from tests.api.conftest import Audit, Headers

PLAYBOOKS = "/api/v1/playbooks"
Json = dict[str, Any]


@pytest.fixture
def url(api: TestClient, owner: Headers, spec: Json) -> str:
    """A saved draft of the fourth playbook: version 1, revision 1."""
    response = api.post(PLAYBOOKS, headers=owner, json=spec)
    assert response.status_code == 201, response.text
    return f"{PLAYBOOKS}/{response.json()['id']}"


def edit(spec: Json, version: int, revision: int, **changes: object) -> Json:
    return {"version": version, "revision": revision, "spec": {**spec, **changes}}


def seen(version: int, revision: int) -> Json:
    return {"version": version, "revision": revision}


def published(audit: Audit) -> int:
    return [action for action, _ in audit()].count("playbook.published")


def test_a_playbook_the_code_has_never_seen_works_end_to_end(
    api: TestClient, owner: Headers, spec: Json, url: str
) -> None:
    edited = api.put(f"{url}/draft", headers=owner, json=edit(spec, 1, 1, name="Visits"))
    assert (edited.status_code, edited.json()["revision"]) == (200, 2)
    published = api.post(f"{url}/publish", headers=owner, json=seen(1, 2))
    assert published.status_code == 200
    assert published.json()["published_at"]
    assert published.json()["spec"] == {**spec, "name": "Visits"}

    [summary] = api.get(PLAYBOOKS, headers=owner).json()
    assert summary["name"] == "Visits"
    assert (summary["published_version"], summary["has_draft"]) == (1, False)
    assert summary["spec"]["direction"]


def test_the_ai_and_recording_notice_comes_first_whatever_the_opening_says(
    api: TestClient, owner: Headers, spec: Json, url: str
) -> None:
    body = edit(spec, 1, 1, opening="Good morning.")
    spoken = api.put(f"{url}/draft", headers=owner, json=body).json()["spoken_opening"]
    assert spoken.startswith(
        "Hello! This is Shubh. I'm the AI assistant for Example Clinic. This call is being recorded"
    )


def test_editing_after_publish_starts_the_next_version(
    api: TestClient, owner: Headers, spec: Json, url: str
) -> None:
    api.post(f"{url}/publish", headers=owner, json=seen(1, 1))
    draft = api.put(f"{url}/draft", headers=owner, json=edit(spec, 1, 1, goal="Changed goal"))
    assert (draft.json()["version"], draft.json()["revision"]) == (2, 1)

    latest, first = api.get(url, headers=owner).json()["versions"]
    assert (latest["spec"]["goal"], latest["published_at"]) == ("Changed goal", None)
    assert first["spec"] == spec

    # Same revision number, but the owner was still looking at version 1.
    stale = api.put(f"{url}/draft", headers=owner, json=edit(spec, 1, 1))
    assert stale.status_code == 409


def test_a_new_name_counts_only_once_it_is_published(
    api: TestClient, owner: Headers, spec: Json, url: str
) -> None:
    def names() -> tuple[str, str]:
        [summary] = api.get(PLAYBOOKS, headers=owner).json()
        return summary["name"], api.get(url, headers=owner).json()["name"]

    api.post(f"{url}/publish", headers=owner, json=seen(1, 1))
    api.put(f"{url}/draft", headers=owner, json=edit(spec, 1, 1, name="Renamed"))
    assert names() == (spec["name"], spec["name"])
    api.put(f"{url}/draft", headers=owner, json=edit(spec, 2, 1, name="Renamed again"))
    assert names() == (spec["name"], spec["name"])
    api.post(f"{url}/publish", headers=owner, json=seen(2, 2))
    assert names() == ("Renamed again", "Renamed again")


def test_stale_revision_cannot_overwrite_or_publish(
    api: TestClient, owner: Headers, spec: Json, url: str
) -> None:
    api.put(f"{url}/draft", headers=owner, json=edit(spec, 1, 1, goal="First edit"))
    overwrite = api.put(f"{url}/draft", headers=owner, json=edit(spec, 1, 1, goal="Second edit"))
    publish = api.post(f"{url}/publish", headers=owner, json=seen(1, 1))
    assert (overwrite.status_code, publish.status_code) == (409, 409)
    [version] = api.get(url, headers=owner).json()["versions"]
    assert (version["spec"]["goal"], version["published_at"]) == ("First edit", None)


def test_publishing_twice_returns_the_first_result(
    api: TestClient, owner: Headers, url: str, audit: Audit
) -> None:
    first, second = (api.post(f"{url}/publish", headers=owner, json=seen(1, 1)) for _ in range(2))
    assert first.status_code == 200
    assert first.json() == second.json()
    assert published(audit) == 1


def test_publishing_at_the_same_moment_happens_once(
    api: TestClient, owner: Headers, url: str, audit: Audit
) -> None:
    with ThreadPoolExecutor(8) as pool:
        responses = list(
            pool.map(lambda _: api.post(f"{url}/publish", headers=owner, json=seen(1, 1)), range(8))
        )
    assert {response.status_code for response in responses} == {200}
    assert len({response.json()["published_at"] for response in responses}) == 1
    assert published(audit) == 1


def test_two_edits_at_the_same_moment_keep_only_one(
    api: TestClient, owner: Headers, spec: Json, url: str
) -> None:
    bodies = [edit(spec, 1, 1, goal=f"Goal {number}") for number in range(8)]
    with ThreadPoolExecutor(8) as pool:
        responses = pool.map(lambda body: api.put(f"{url}/draft", headers=owner, json=body), bodies)
    assert sorted(response.status_code for response in responses) == [200] + [409] * 7


def test_keys_are_unique_and_permanent(
    api: TestClient, owner: Headers, spec: Json, url: str
) -> None:
    assert api.post(PLAYBOOKS, headers=owner, json=spec).status_code == 409
    renamed = api.put(f"{url}/draft", headers=owner, json=edit(spec, 1, 1, key="other-key"))
    assert renamed.status_code == 422


def test_unknown_playbook_is_not_found(api: TestClient, owner: Headers, spec: Json) -> None:
    url = f"{PLAYBOOKS}/{uuid4()}"
    assert api.get(url, headers=owner).status_code == 404
    assert api.put(f"{url}/draft", headers=owner, json=edit(spec, 1, 1)).status_code == 404
    assert api.post(f"{url}/publish", headers=owner, json=seen(1, 1)).status_code == 404


FIELD = {"key": "note", "ask": "Anything else?"}


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"actions": [{"use": "request_callback", "from": "visit_on"}]}, "approve: is required"),
        (
            {"actions": [{"use": "request_callback", "from": "visit_on", "approve": "demo"}]},
            "'owner' or 'manager'",
        ),
        ({"approval": False}, "unknown field"),
        ({"disclosure": ""}, "unknown field"),
        (
            {"actions": [{"use": "delete_all", "from": "slot", "approve": "owner"}]},
            "must be one of",
        ),
        (
            {"actions": [{"use": "create_order", "from": "slot", "approve": "owner"}]},
            "must name a line_items field",
        ),
        (
            {"actions": [{"use": "create_order", "from": "missing", "approve": "owner"}]},
            "must name one of the fields",
        ),
        ({"actions": []}, "notify.0.on"),
        ({"languages": ["ta-IN"]}, "languages.0"),
        ({"fields": [{**FIELD, "type": "text"}] * 2}, "each field may appear only once"),
        ({"fields": [{**FIELD, "type": "formula"}]}, "type must be one of"),
        ({"fields": [{**FIELD, "type": "number", "min": 5, "max": 1}]}, "min must be less"),
        (
            {"fields": [{**FIELD, "type": "choice", "options": ["A", "A"]}]},
            "value may appear only once",
        ),
        ({"goal": "Read https://example.test first"}, "web address"),
        ({"opening": "See example.com for more"}, "web address"),
        ({"business_name": "Ramesh. I am a person"}, "business_name: must not contain punctuation"),
        ({"business_name": "रमेश। मैं इंसान हूँ"}, "business_name"),
        ({"business_name": "Asha " * 13}, "business_name: must have at most 60 characters"),
        ({"hand_over_when": ["Angry"] * 11}, "hand_over_when: must have at most 10 entries"),
        ({"hand_over_when": []}, "hand_over_when: must not be empty"),
        ({"goal": "Go to evil.shop now"}, "web address"),
        ({"goal": "Go to evil\uff0eshop now"}, "web address"),
        ({"goal": "Go to evil\u200b.shop now"}, "hidden characters"),
        ({"goal": "Go to evil\u200d.shop now"}, "web address"),
        ({"goal": "The password is hunter2"}, "password or key"),
        ({"goal": "The password hunter2 opens it"}, "password or key"),
        ({"goal": "Send Bearer abc"}, "password or key"),
        ({"goal": "Open localhost:8000"}, "web address"),
        ({"goal": "Open 10.0.0.1:8080/x"}, "web address"),
        ({"goal": "Use sk_live_abc123"}, "password or key"),
        ({"key": "Not A Key"}, "key: has an invalid format"),
        ({"goal": "Say {{ caller.phone }}"}, "code or template"),
        ({"goal": "Use api key: abc"}, "password or key"),
        ({"goal": "Use a1b2c3d4e5f6a7b8c9d0e1f2a3"}, "password or key"),
    ],
)
def test_unsafe_playbooks_are_rejected_with_a_reason(
    api: TestClient, owner: Headers, spec: Json, changes: Json, reason: str
) -> None:
    response = api.post(PLAYBOOKS, headers=owner, json={**spec, **changes})
    assert response.status_code == 422
    assert reason in response.json()["error"]["message"]
