"""How much one business may store. Anyone may open one, and disk space is shared by all."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import Base
from app.core.errors import Conflict
from app.core.tenancy import lock_for_business

# Tables that people fill directly. Everything else follows from a call, and calls cost money, so
# the spend cap already limits those rows and the recordings on disk.
MAX_ROWS = {
    "contacts": 10_000,
    "products": 5_000,
    # `GET /playbooks` answers with all of them. A higher limit here needs pages there.
    "playbooks": 50,
    "playbook_versions": 1_000,
    "invitations": 500,
    "proposal_edits": 10_000,
    "order_steps": 50_000,
    "dispatches": 50_000,
    "bills": 50_000,
    # One that never connects costs nothing, but still leaves a row.
    "calls": 10_000,
    "runs": 1_000,
    "run_people": 20_000,
}


async def require_room(session: AsyncSession, table: type[Base], adding: int = 1) -> None:
    """Joins the transaction that adds the rows. Two requests cannot fill the last place twice."""
    name = table.__tablename__
    await lock_for_business(session, f"rows:{name}")
    saved = await session.scalar(select(func.count()).select_from(table)) or 0
    if saved + adding > MAX_ROWS[name]:
        what = name.replace("_", " ")
        raise Conflict(
            f"Nothing was saved, because your business can keep at most {MAX_ROWS[name]} {what}."
        )
