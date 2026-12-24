"""Setup commands: `python -m app.cli --help`."""

import argparse
import asyncio
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPO_ROOT, load_settings
from app.core.db import create_engine, create_session_factory
from app.core.errors import Conflict, DomainError, describe_validation
from app.core.roles import Role, StaffRole
from app.identity.accounts import invite
from app.identity.repository import active_user_by_email
from app.identity.schemas import NewInvitation
from app.playbooks.files import read_playbooks
from app.playbooks.service import create_playbook
from app.playbooks.spec import PlaybookSpec
from app.registry import all_actions


async def invite_owner(session: AsyncSession, app_origin: str, email: str) -> None:
    invitation = NewInvitation.model_validate({"email": email, "role": StaffRole.OWNER})
    issued = await invite(session, app_origin, invitation, invited_by=None)
    print(f"Open this link within 48 hours to set a password. It works once:\n{issued.link}")


async def load_playbooks(
    session: AsyncSession, owner_email: str, specs: dict[str, PlaybookSpec]
) -> None:
    """Adds missing playbooks as drafts. Existing ones may hold an owner's edits, so they stay."""
    async with session.begin():
        owner = await active_user_by_email(session, owner_email.lower())
    if owner is None or owner.role is not Role.OWNER:
        raise SystemExit("--owner must be the email of an active owner.")
    # Read now: a rollback after a conflict expires the loaded user.
    owner_id = owner.id
    registry = all_actions()
    for filename, spec in specs.items():
        try:
            await create_playbook(session, registry, spec, owner_id)
        except Conflict:
            print(f"{filename}: already exists, left unchanged")
        except DomainError as error:
            raise SystemExit(f"{filename}: {error}") from None
        else:
            print(f"{filename}: added as a draft")


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    owner = commands.add_parser("invite-owner", help="print a sign-up link for an owner")
    owner.add_argument("--email", required=True)
    playbooks = commands.add_parser("load-playbooks", help="add missing playbooks as drafts")
    playbooks.add_argument("--owner", required=True, help="email of the owner who is adding them")
    playbooks.add_argument("--directory", type=Path, default=REPO_ROOT / "playbooks")
    return parser.parse_args()


async def _run(arguments: argparse.Namespace) -> None:
    settings = load_settings()
    engine = create_engine(settings.database_url.get_secret_value())
    try:
        async with create_session_factory(engine)() as session:
            if arguments.command == "invite-owner":
                await invite_owner(session, settings.app_origin, arguments.email)
            else:
                await load_playbooks(session, arguments.owner, read_playbooks(arguments.directory))
    except ValidationError as error:
        raise SystemExit(describe_validation(error.errors())) from None
    except DomainError as error:
        raise SystemExit(str(error)) from None
    finally:
        await engine.dispose()


def main() -> None:
    asyncio.run(_run(_arguments()))


if __name__ == "__main__":
    main()
