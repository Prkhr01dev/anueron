import sys
from collections.abc import Callable
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session as DbSession

from app import cli
from app.core.config import REPO_ROOT
from app.core.roles import Role
from tests.conftest import BUSINESS_ID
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


def test_a_reset_link_is_printed_once_and_only_its_hash_is_saved(
    run: Run, sync_engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    add_user(sync_engine, "asha@example.test", Role.MANAGER)
    run("reset-password", " Asha@Example.test ")
    link = capsys.readouterr().out.splitlines()[-1]
    prefix = f"{VALID_SETTINGS['APP_ORIGIN']}/reset-password#token="
    assert link.startswith(prefix)
    with sync_engine.connect() as connection:
        rows = "SELECT to_jsonb(r)::text, expires_at - created_at FROM password_resets r"
        [(saved, lifetime)] = connection.execute(text(rows)).all()
        [event] = connection.execute(
            text("SELECT action, actor_id, to_jsonb(e)::text FROM audit_events e")
        ).all()
    token = link.removeprefix(prefix)
    assert token not in saved + event[2]
    assert timedelta(minutes=59) < lifetime <= timedelta(minutes=61)
    assert (event.action, event.actor_id) == ("user.password_reset_link_created", None)
    assert "asha" not in event[2]


def test_no_reset_link_for_an_unknown_or_deactivated_account(
    run: Run, sync_engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    add_user(sync_engine, "asha@example.test", Role.MANAGER)
    with sync_engine.begin() as connection:
        connection.execute(text("UPDATE users SET is_active = false"))
    for email, why in (
        ("nobody@example.test", "No account has this email"),
        ("asha@example.test", "deactivated"),
        ("not an email", "No account has this email"),
    ):
        with pytest.raises(SystemExit, match=why):
            run("reset-password", email)
    assert capsys.readouterr().out == ""
    with sync_engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM password_resets")) == 0


def test_a_new_business_starts_empty_and_may_reach_people(
    run: Run, sync_engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    run("invite-owner", "--email", "asha@example.test", "--business", " Asha Stores ")
    assert "/sign-up#token=" in capsys.readouterr().out
    with sync_engine.connect() as connection:
        [row] = connection.execute(
            text(
                "SELECT name, may_reach_people, plan FROM businesses JOIN invitations"
                " ON business_id = businesses.id"
            )
        )
    assert tuple(row) == ("Asha Stores", True, "full")

    # Now there are two, so the next invitation has to say which.
    with pytest.raises(SystemExit, match="--business"):
        run("invite-owner", "--email", "ravi@example.test")
    run("invite-owner", "--email", "ravi@example.test", "--business-id", str(BUSINESS_ID))
    with pytest.raises(SystemExit, match="Business not found"):
        run("invite-owner", "--email", "ravi@example.test", "--business-id", str(uuid4()))
    with pytest.raises(SystemExit, match="single line"):
        run("invite-owner", "--email", "ravi@example.test", "--business", "Two\nlines")


def test_the_operator_decides_who_may_reach_people(
    run: Run, sync_engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    for flag, shown in (("--no-allow", "may not reach people"), ("--allow", "may reach people")):
        run("reach-people", "--business-id", str(BUSINESS_ID), flag)
        run("businesses")
        assert capsys.readouterr().out.split("  ") == [
            str(BUSINESS_ID),
            shown,
            "full",
            "Test Traders\n",
        ]
    with sync_engine.connect() as connection:
        events = connection.execute(text("SELECT action, detail FROM audit_events ORDER BY id"))
        assert [tuple(event) for event in events] == [
            ("business.reach_changed", {"allowed": False}),
            ("business.reach_changed", {"allowed": True}),
        ]
    with pytest.raises(SystemExit, match="Business not found"):
        run("reach-people", "--business-id", str(uuid4()), "--allow")


def test_the_operator_decides_who_has_only_the_free_call(
    run: Run, sync_engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    for plan in ("free", "full"):
        run("set-plan", "--business-id", str(BUSINESS_ID), "--plan", plan)
        run("businesses")
        assert capsys.readouterr().out.split("  ")[2] == plan
    with sync_engine.connect() as connection:
        events = connection.execute(text("SELECT action, detail FROM audit_events ORDER BY id"))
        assert [tuple(event) for event in events] == [
            ("business.plan_changed", {"plan": "free"}),
            ("business.plan_changed", {"plan": "full"}),
        ]
    with pytest.raises(SystemExit, match="Business not found"):
        run("set-plan", "--business-id", str(uuid4()), "--plan", "full")


def test_the_operator_limits_what_one_business_may_spend(
    run: Run, sync_engine: Engine, capsys: pytest.CaptureFixture[str]
) -> None:
    one = ("set-spend-cap", "--business-id", str(BUSINESS_ID))
    run(*one, "--rupees", "100")
    run("businesses")
    assert "  full  up to ₹100  Test Traders" in capsys.readouterr().out
    run(*one, "--none")
    run("businesses")
    assert "up to" not in capsys.readouterr().out
    with sync_engine.connect() as connection:
        events = connection.execute(text("SELECT action, detail FROM audit_events ORDER BY id"))
        assert [tuple(event) for event in events] == [
            ("business.spend_cap_changed", {"paise": 10_000}),
            ("business.spend_cap_changed", {"paise": None}),
        ]
    for wrong in ("-1", "1.5", "100001"):
        with pytest.raises(SystemExit):
            run(*one, "--rupees", wrong)
    with pytest.raises(SystemExit, match="Business not found"):
        run("set-spend-cap", "--business-id", str(uuid4()), "--rupees", "100")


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
