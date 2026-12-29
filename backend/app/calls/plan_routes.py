"""What one's own business may call, and whom to ask for more (FR-26)."""

from datetime import timedelta

from fastapi import APIRouter, Depends, Response

from app.calls.ending import CALL_MINUTES, FREE_CALLS, cost_of
from app.calls.repository import count_connected, spent_paise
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
    free_calls_left: int | None
    """At 0 no other call can start, and everything else goes on working. Null: no such limit."""


class Contact(Schema):
    email: str | None


@router.get("/plan")
async def plan(_: Staff, session: SessionDep) -> PlanDetail:
    own = await business(session)
    minutes = CALL_MINUTES[own.plan]
    left = None
    if own.plan is Plan.FREE:
        if own.spend_cap_paise is None:
            unused = FREE_CALLS - await count_connected(session)
        else:
            room = own.spend_cap_paise - await spent_paise(session)
            unused = room // cost_of(timedelta(minutes=minutes))
        left = max(0, unused)
    return PlanDetail(
        kind=own.plan,
        call_minutes=minutes,
        free_calls_left=left,
    )


@router.get("/contact", dependencies=[Depends(public)])
async def contact(settings: SettingsDep, response: Response) -> Contact:
    # The landing page has another address. Without credentials, this opens nothing else.
    response.headers["Access-Control-Allow-Origin"] = "*"
    return Contact(email=settings.contact_email)
