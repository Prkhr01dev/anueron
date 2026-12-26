"""What an owner and the worker do, as small steps the tests share."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Protocol
from uuid import UUID

from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.calls.models import Call
from app.contacts.models import ContactKind
from app.core.schemas import IST
from tests.api.conftest import Headers

Json = dict[str, Any]
RUNS = "/api/v1/runs"
OUR_NUMBER = "+919000000001"
# Yesterday, so that a job made to wait until calling hours is due again at once.
NOON = (datetime.now(IST) - timedelta(days=1)).replace(hour=12, minute=0, second=0, microsecond=0)
EVERYONE: Json = {"everyone": True}


class AddPerson(Protocol):
    def __call__(
        self,
        name: str = ...,
        *,
        agreed: bool = ...,
        suppressed: bool = ...,
        kind: ContactKind = ...,
    ) -> UUID: ...


class Work(Protocol):
    def __call__(self, now: datetime = ..., **changes: object) -> bool: ...


@dataclass(frozen=True)
class Runs:
    api: TestClient
    owner: Headers
    playbook: Json

    def plan(self, audience: Json, message: str | None = None) -> Json:
        return {"playbook_id": self.playbook["id"], "audience": audience, "message": message}

    def preview(self, audience: Json = EVERYONE, message: str | None = None) -> Json:
        plan = self.plan(audience, message)
        response = self.api.post(f"{RUNS}/preview", json=plan, headers=self.owner)
        assert response.status_code == 200, response.text
        seen: Json = response.json()
        return seen

    def try_launch(
        self, seen: str, audience: Json = EVERYONE, message: str | None = None
    ) -> Response:
        body = self.plan(audience, message) | {"seen": seen, "is_not_advertising": True}
        response: Response = self.api.post(RUNS, json=body, headers=self.owner)
        return response

    def launch(self, audience: Json = EVERYONE, message: str | None = None) -> Json:
        response = self.try_launch(self.preview(audience, message)["seen"], audience, message)
        assert response.status_code == 201, response.text
        launched: Json = response.json()
        return launched

    def get(self, run_id: str) -> Json:
        found: Json = self.api.get(f"{RUNS}/{run_id}", headers=self.owner).json()
        return found

    def people(self, run_id: str) -> list[Json]:
        response = self.api.get(f"{RUNS}/{run_id}/people", headers=self.owner)
        listed: list[Json] = response.json()["items"]
        return listed

    def stop(self, run_id: str) -> Response:
        response: Response = self.api.post(f"{RUNS}/{run_id}/stop", headers=self.owner)
        return response


def counts(run: Json) -> dict[str | None, int]:
    return {each["state"]: each["count"] for each in run["counts"]}


def saved_calls(db: DbSession) -> list[Call]:
    db.expire_all()
    found = list(db.scalars(select(Call).order_by(Call.id)))
    db.rollback()
    return found
