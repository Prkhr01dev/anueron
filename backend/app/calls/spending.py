"""The spend caps. Every paid request reserves its worst case under them first (SECURITY M5)."""

from collections.abc import Mapping
from datetime import datetime, time
from enum import StrEnum
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.models import Call, CallState
from app.calls.repository import lock_spending, spent_paise
from app.calls.schemas import Pause
from app.core.config import SpendCaps
from app.core.schemas import IST
from app.core.tenancy import across_businesses
from app.identity.repository import business
from app.jobs.queue import Subjects, waiting_jobs


class Cap(StrEnum):
    """Also the reason kept with a job that has to wait."""

    BUSINESS = "business_spend_cap"
    DAILY = "daily_spend_cap"
    TOTAL = "spend_cap"


_PAUSES: Mapping[str, Pause] = {
    Cap.BUSINESS: Pause.SPENDING_LIMIT,
    Cap.DAILY: Pause.DAILY_LIMIT,
    Cap.TOTAL: Pause.SPENDING_LIMIT,
    # Sarvam's own answer. It means that the account has no credits left.
    "sarvam_402": Pause.NO_CREDITS,
}


async def paused_calls(session: AsyncSession, calls: Subjects) -> dict[UUID, Pause]:
    """Those whose recording, transcript or answers wait for money, and why."""
    # A call that was not made has a reason of its own, though its dialling job may still wait.
    made = select(Call.id).where(
        Call.id.in_(calls), Call.state.not_in([CallState.QUEUED, CallState.CANCELLED])
    )
    jobs = await waiting_jobs(session, made, _PAUSES)
    return {job.subject_id: _PAUSES[job.error] for job in jobs if job.error}


async def cap_in_the_way(session: AsyncSession, caps: SpendCaps, worst_paise: int) -> Cap | None:
    """Joins the transaction that saves the reservation, and lets one in at a time."""
    await lock_spending(session)
    return await cap_passed(session, caps, worst_paise)


async def cap_passed(session: AsyncSession, caps: SpendCaps, adding_paise: int = 0) -> Cap | None:
    """An answer for now. Only the lock above keeps it true until something is saved."""
    midnight = datetime.combine(datetime.now(IST), time(), IST)
    own = await spent_paise(session)
    own_cap = (await business(session)).spend_cap_paise
    async with across_businesses(session):
        today = await spent_paise(session, since=midnight)
        total = await spent_paise(session)
    checks = (
        (Cap.BUSINESS, own, own_cap),
        (Cap.BUSINESS, own, caps.business),
        (Cap.DAILY, today, caps.daily),
        (Cap.TOTAL, total, caps.total),
    )
    for cap, spent, most in checks:
        if most is not None and spent + adding_paise > most:
            return cap
    return None
