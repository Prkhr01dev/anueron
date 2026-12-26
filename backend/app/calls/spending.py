"""The spend caps. Every paid request reserves its worst case under them first (SECURITY M5)."""

from datetime import datetime, time
from enum import StrEnum

from sqlalchemy.ext.asyncio import AsyncSession

from app.calls.repository import lock_spending, spent_paise
from app.core.config import SpendCaps
from app.core.schemas import IST
from app.core.tenancy import across_businesses


class Cap(StrEnum):
    """Also the reason kept with a job that has to wait."""

    BUSINESS = "business_spend_cap"
    DAILY = "daily_spend_cap"
    TOTAL = "spend_cap"


async def cap_in_the_way(session: AsyncSession, caps: SpendCaps, worst_paise: int) -> Cap | None:
    """Joins the transaction that saves the reservation, and lets one in at a time."""
    await lock_spending(session)
    return await cap_passed(session, caps, worst_paise)


async def cap_passed(session: AsyncSession, caps: SpendCaps, adding_paise: int = 0) -> Cap | None:
    """An answer for now. Only the lock above keeps it true until something is saved."""
    midnight = datetime.combine(datetime.now(IST), time(), IST)
    own = await spent_paise(session)
    async with across_businesses(session):
        today = await spent_paise(session, since=midnight)
        total = await spent_paise(session)
    checks = (
        (Cap.BUSINESS, own, caps.business),
        (Cap.DAILY, today, caps.daily),
        (Cap.TOTAL, total, caps.total),
    )
    for cap, spent, most in checks:
        if most is not None and spent + adding_paise > most:
            return cap
    return None
