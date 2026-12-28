"""A bill for an approved order. A person sets each price; the sums are worked out here."""

from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.commerce import bill_repository as repository
from app.commerce.models import Bill, BillLine
from app.commerce.order_repository import lock_order
from app.commerce.schemas import BillDetail, NewBill, SellerDetails
from app.core.errors import InvalidInput, StaleVersion, found
from app.core.ids import new_id
from app.core.quotas import require_room
from app.core.schemas import IST
from app.core.tenancy import lock_for_business
from app.core.transactions import add_first
from app.identity.repository import business

_APRIL = 4


async def make_bill(
    session: AsyncSession, order_id: UUID, wanted: NewBill, staff_id: UUID
) -> BillDetail:
    """Also a corrected one, which gets a number of its own and counts instead of the last."""
    prices = {line.product_id: line.price for line in wanted.prices}
    async with session.begin():
        found(await lock_order(session, order_id), "Order")
        if wanted.seen_bills != await repository.count_bills(session, order_id):
            raise StaleVersion
        lines = await repository.order_lines(session, order_id)
        if len(prices) != len(wanted.prices) or prices.keys() != {
            line.product_id for line in lines
        }:
            raise InvalidInput("prices: give one price for each product of this order")
        goods = sum(line.quantity * prices[line.product_id] for line in lines)
        if wanted.discount > goods:
            raise InvalidInput("discount: must not be more than the goods cost")
        await require_room(session, Bill)
        year = _financial_year(datetime.now(IST))
        # Two bills at once would otherwise take the same number.
        await lock_for_business(session, "bill_numbers")
        bill = Bill(
            id=new_id(),
            order_id=order_id,
            year=year,
            number=await repository.last_number(session, year) + 1,
            seller=(await business(session)).name,
            **wanted.model_dump(include={*SellerDetails.model_fields, "note"}),
            delivery_paise=wanted.delivery,
            discount_paise=wanted.discount,
            created_by=staff_id,
        )
        await add_first(session, bill)
        session.add_all(
            BillLine(bill_id=bill.id, order_line_id=line.id, price_paise=prices[line.product_id])
            for line in lines
        )
        record(session, staff_id, "bill.made", bill.id, order_id=str(order_id))
    return await get_bill(session, bill.id)


async def last_seller(session: AsyncSession) -> SellerDetails:
    return await repository.last_seller(session)


async def get_bill(session: AsyncSession, bill_id: UUID) -> BillDetail:
    return found(await repository.bill(session, bill_id), "Bill")


def _financial_year(day: datetime) -> int:
    return day.year if day.month >= _APRIL else day.year - 1
