"""Setup commands: `python -m app.cli --help`."""

import argparse
import asyncio
from pathlib import Path
from uuid import UUID

from pydantic import TypeAdapter, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import REPO_ROOT, load_settings
from app.core.db import create_engine, create_session_factory
from app.core.errors import Conflict, DomainError, NotFound, describe_validation
from app.core.roles import Role, StaffRole
from app.core.tenancy import across_businesses, acting_for, as_operator, business_with
from app.identity import repository as identity
from app.identity.accounts import invite
from app.identity.businesses import add_business, allow_reaching_people, set_plan, set_spend_cap
from app.identity.models import Plan, User
from app.identity.resets import create_reset_link
from app.identity.schemas import BusinessName, NewInvitation
from app.playbooks.files import read_playbooks
from app.playbooks.service import create_playbook
from app.playbooks.spec import PlaybookSpec
from app.registry import all_actions

_MOST_RUPEES = 100_000


async def invite_owner(
    session: AsyncSession, app_origin: str, email: str, business_id: UUID | None, name: str | None
) -> None:
    # Checked before a business is added for it.
    invitation = NewInvitation.model_validate({"email": email, "role": StaffRole.OWNER})
    if name is not None:
        business_id = await add_business(session, TypeAdapter(BusinessName).validate_python(name))
        print(f"Added the business {business_id}")
    business_id = business_id or await _only_business(session)
    with acting_for(business_id):
        async with session.begin():
            if not await identity.is_business(session, business_id):
                raise NotFound("Business not found.")
        issued = await invite(session, app_origin, invitation, invited_by=None)
    print(f"Open this link within 48 hours to set a password. It works once:\n{issued.link}")


async def reset_password(session: AsyncSession, app_origin: str, email: str) -> None:
    link = await create_reset_link(session, app_origin, email.strip().lower())
    print(
        "Give this link only to the person themselves: it opens their account."
        " It works once, within 1 hour, and replaces any earlier one."
        f"\n{link}"
    )


async def _only_business(session: AsyncSession) -> UUID:
    async with session.begin(), across_businesses(session):
        only = await identity.only_business(session)
    if only is None:
        raise SystemExit("Say which business: --business NAME for a new one, or --business-id ID.")
    return only


async def list_businesses(session: AsyncSession) -> None:
    async with session.begin(), as_operator(session):
        for business in await identity.businesses(session):
            reach = "may reach people" if business.may_reach_people else "may not reach people"
            most = business.spend_cap_paise
            cap = "" if most is None else f"  up to ₹{most / 100:g}"
            print(f"{business.id}  {reach}  {business.plan}{cap}  {business.name}")


async def load_playbooks(
    session: AsyncSession, owner_email: str, specs: dict[str, PlaybookSpec]
) -> None:
    """Adds missing playbooks as drafts. Existing ones may hold an owner's edits, so they stay."""
    refusal = SystemExit("--owner must be the email of an active owner.")
    business_id = await business_with(session, User.email, owner_email.lower())
    if business_id is None:
        raise refusal
    with acting_for(business_id):
        async with session.begin():
            owner = await identity.active_user_by_email(session, owner_email.lower())
        if owner is None or owner.role is not Role.OWNER:
            raise refusal
        # Read now: a rollback after a conflict expires the loaded user.
        await _add_drafts(session, owner.id, specs)


async def _add_drafts(
    session: AsyncSession, owner_id: UUID, specs: dict[str, PlaybookSpec]
) -> None:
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


def _rupees(text: str) -> int:
    amount = int(text)
    if not 0 <= amount <= _MOST_RUPEES:
        raise argparse.ArgumentTypeError(f"must be between 0 and {_MOST_RUPEES}")
    return amount


def _arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    owner = commands.add_parser("invite-owner", help="print a sign-up link for an owner")
    owner.add_argument("--email", required=True)
    business = owner.add_mutually_exclusive_group()
    business.add_argument("--business", metavar="NAME", help="add a new business with this name")
    business.add_argument("--business-id", type=UUID, help="an existing one, from `businesses`")
    reset = commands.add_parser(
        "reset-password", help="print a link for someone who forgot their password"
    )
    reset.add_argument("email", help="of the account")
    commands.add_parser("businesses", help="list the businesses on this deployment")
    reach = commands.add_parser(
        "reach-people", help="decide if a business may use phone lines, phone calls and WhatsApp"
    )
    reach.add_argument("--business-id", type=UUID, required=True)
    reach.add_argument("--allow", action=argparse.BooleanOptionalAction, required=True)
    plan = commands.add_parser("set-plan", help="decide if a business has only the free calls")
    plan.add_argument("--business-id", type=UUID, required=True)
    plan.add_argument("--plan", type=Plan, choices=list(Plan), required=True)
    cap = commands.add_parser(
        "set-spend-cap", help="limit what a business may spend in all, instead of its free calls"
    )
    cap.add_argument("--business-id", type=UUID, required=True)
    amount = cap.add_mutually_exclusive_group(required=True)
    amount.add_argument("--rupees", type=_rupees, help="including what it has already spent")
    amount.add_argument("--none", action="store_true", help="take the limit away")
    playbooks = commands.add_parser("load-playbooks", help="add missing playbooks as drafts")
    playbooks.add_argument("--owner", required=True, help="email of the owner who is adding them")
    playbooks.add_argument("--directory", type=Path, default=REPO_ROOT / "playbooks")
    return parser.parse_args()


async def _run(arguments: argparse.Namespace) -> None:
    settings = load_settings()
    engine = create_engine(settings.database_url.get_secret_value())
    try:
        async with create_session_factory(engine)() as session:
            match arguments.command:
                case "invite-owner":
                    await invite_owner(
                        session,
                        settings.app_origin,
                        arguments.email,
                        arguments.business_id,
                        arguments.business,
                    )
                case "reset-password":
                    await reset_password(session, settings.app_origin, arguments.email)
                case "businesses":
                    await list_businesses(session)
                case "reach-people":
                    await allow_reaching_people(
                        session, arguments.business_id, allowed=arguments.allow
                    )
                case "set-plan":
                    await set_plan(session, arguments.business_id, arguments.plan)
                case "set-spend-cap":
                    paise = None if arguments.none else arguments.rupees * 100
                    await set_spend_cap(session, arguments.business_id, paise)
                case _:
                    specs = read_playbooks(arguments.directory)
                    await load_playbooks(session, arguments.owner, specs)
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
