"""What one's own business may call, and whom to ask for more (FR-26)."""

from fastapi import APIRouter, Depends, Response

from app.calls.ending import CALL_MINUTES
from app.calls.repository import has_connected
from app.core.deps import SessionDep, SettingsDep
from app.core.schemas import Schema
from app.identity.access import Staff, public
from app.identity.models import Plan
from app.identity.repository import business

router = APIRouter(tags=["plan"])


class PlanDetail(Schema):
    kind: Plan
    call_minutes: int
    """The longest that one call may last."""
    is_free_call_used: bool
    """No other call can start. Everything else goes on working."""


class Contact(Schema):
    email: str | None


@router.get("/plan")
async def plan(_: Staff, session: SessionDep) -> PlanDetail:
    own = (await business(session)).plan
    return PlanDetail(
        kind=own,
        call_minutes=CALL_MINUTES[own],
        is_free_call_used=own is Plan.FREE and await has_connected(session),
    )


@router.get("/contact", dependencies=[Depends(public)])
async def contact(settings: SettingsDep, response: Response) -> Contact:
    # The landing page has another address. Without credentials, this opens nothing else.
    response.headers["Access-Control-Allow-Origin"] = "*"
    return Contact(email=settings.contact_email)
