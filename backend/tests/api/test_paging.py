from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete
from sqlalchemy.orm import Session as DbSession

from app.contacts.models import Contact, ContactKind
from app.core.ids import new_id
from tests.api.conftest import Headers
from tests.db.world import contact, save

CONTACTS = "/api/v1/contacts"
PageAt = Callable[..., tuple[list[str], str | None]]


@pytest.fixture
def page_at(api: TestClient, manager: Headers) -> PageAt:
    def get(before: str | None = None, **query: object) -> tuple[list[str], str | None]:
        params = query | ({"before": before} if before else {})
        response = api.get(CONTACTS, headers=manager, params=params)
        assert response.status_code == 200, response.text
        page: dict[str, Any] = response.json()
        return [item["name"] for item in page["items"]], page["next_before"]

    return get


def add(engine: Engine, *names: str, kind: ContactKind = ContactKind.SHOP) -> None:
    # IDs made within one millisecond come in any order.
    ids = sorted(new_id() for _ in names)
    with DbSession(engine) as db, db.begin():
        for row_id, name in zip(ids, names, strict=True):
            save(db, contact(id=row_id, name=name, kind=kind))


@pytest.mark.parametrize("limit", [10, 25, 50])
def test_every_row_is_on_exactly_one_page(page_at: PageAt, sync_engine: Engine, limit: int) -> None:
    names = [f"Shop {number}" for number in range(50)]
    add(sync_engine, *names)
    add(sync_engine, "A customer", kind=ContactKind.CUSTOMER)
    seen: list[str] = []
    sizes: list[int] = []
    before: str | None = None
    while before or not sizes:
        rows, before = page_at(before, limit=limit, q="Shop", kind="shop")
        seen += rows
        sizes.append(len(rows))
    assert seen == names[::-1]
    # Also when the last page is exactly full: no empty one follows.
    assert sizes == [limit] * (50 // limit)


def test_rows_that_come_or_go_do_not_move_the_next_page(
    page_at: PageAt, sync_engine: Engine
) -> None:
    add(sync_engine, *(f"Shop {number}" for number in range(6)))
    first, before = page_at(limit=2, q="Shop")
    assert first == ["Shop 5", "Shop 4"]
    add(sync_engine, "Shop 6")
    with DbSession(sync_engine) as db, db.begin():
        # The row that the cursor names is itself gone.
        db.execute(delete(Contact).where(Contact.name == "Shop 4"))
    assert page_at(before, limit=2, q="Shop")[0] == ["Shop 3", "Shop 2"]
