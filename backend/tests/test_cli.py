import sys
from collections.abc import Callable

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session as DbSession

from app import cli
from app.core.config import REPO_ROOT
from app.core.roles import Role
from tests.db.world import save, user
from tests.test_config import VALID as VALID_SETTINGS

Run = Callable[..., None]


@pytest.fixture
def run(sync_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> Run:
    url = sync_engine.url.render_as_string(hide_password=False)
    for name, value in (VALID_SETTINGS | {"DATABASE_URL": url}).items():
        monkeypatch.setenv(name, value)

    def main(*arguments: str) -> None:
        monkeypatch.setattr(sys, "argv", ["app.cli", *arguments])
        cli.main()

    return main


def add_user(engine: Engine, email: str, role: Role) -> None:
    with DbSession(engine) as session, session.begin():
        save(session, user(email=email, role=role))


def test_the_first_owner_gets_a_link_not_a_password(
    run: Run, sync_engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    run("invite-owner", "--email", "Owner@example.test")
    assert f"{VALID_SETTINGS['APP_ORIGIN']}/sign-up#token=" in capsys.readouterr().out
    with sync_engine.connect() as connection:
        [invitation] = connection.execute(text("SELECT * FROM invitations")).all()
    assert (invitation.email, invitation.role) == ("owner@example.test", "owner")
    assert invitation.invited_by is None


def test_loading_the_shipped_playbooks_twice_adds_them_once(run: Run, sync_engine: Engine) -> None:
    add_user(sync_engine, "owner@example.test", Role.OWNER)
    for _ in range(2):
        run("load-playbooks", "--owner", "owner@example.test")
    with sync_engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT key, version, published_at FROM playbooks JOIN playbook_versions v"
                " ON v.playbook_id = playbooks.id ORDER BY key"
            )
        ).all()
    files = sorted(path.stem for path in (REPO_ROOT / "playbooks").glob("*.yaml"))
    assert files == ["order-desk", "product-feedback", "restock-calls"]
    assert [tuple(row) for row in rows] == [(key, 1, None) for key in files]


def test_only_an_owner_can_load_playbooks(run: Run, sync_engine: Engine) -> None:
    add_user(sync_engine, "manager@example.test", Role.MANAGER)
    with pytest.raises(SystemExit, match="active owner"):
        run("load-playbooks", "--owner", "manager@example.test")
