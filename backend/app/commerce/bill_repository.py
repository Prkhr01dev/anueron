from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.commerce import order_repository
from app.commerce.models import Bill, BillLine, OrderLine, OrderStage, Product
from app.commerce.schemas import BillDetail, BillLineDetail, SellerDetails
from app.identity.models import User
from app.identity.repository import shown_name


async def count_bills(session: AsyncSession, order_id: UUID) -> int:
    count = select(func.count()).select_from(Bill).where(Bill.order_id == order_id)
    return await session.scalar(count) or 0


async def last_number(session: AsyncSession, year: int) -> int:
    return await session.scalar(select(func.max(Bill.number)).where(Bill.year == year)) or 0


async def last_seller(session: AsyncSession) -> SellerDetails:
    """What the newest bill said about the business. Nothing before the first one."""
    newest = select(Bill).order_by(Bill.year.desc(), Bill.number.desc()).limit(1)
    bill = await session.scalar(newest)
    return _seller(bill) if bill else SellerDetails()


def _seller(bill: Bill) -> SellerDetails:
    return SellerDetails(
        seller_address=bill.seller_address,
        seller_phone=bill.seller_phone,
        seller_gstin=bill.seller_gstin,
    )


async def order_lines(session: AsyncSession, order_id: UUID) -> Sequence[OrderLine]:
    return (await session.scalars(select(OrderLine).where(OrderLine.order_id == order_id))).all()


async def bill(session: AsyncSession, bill_id: UUID) -> BillDetail | None:
    made = select(Bill, shown_name).join(User, User.id == Bill.created_by)
    row = (await session.execute(made.where(Bill.id == bill_id))).one_or_none()
    if row is None:
        return None
    saved, created_by = row
    order = await order_repository.order(session, saved.order_id)
    if order is None:
        return None
    lines = await _lines(session, bill_id)
    brief = next(each for each in order.bills if each.id == bill_id)
    is_out = order.stage is OrderStage.HANDED_OVER
    return BillDetail(
        **brief.model_dump(),
        order_id=order.id,
        seller=saved.seller,
        customer=order.contact_name,
        address=order.address,
        created_by=created_by,
        is_replaced=order.bills[-1].id != bill_id,
        lines=lines,
        goods_paise=sum(line.amount_paise for line in lines),
        discount_paise=saved.discount_paise,
        delivery_paise=saved.delivery_paise,
        note=saved.note,
        **_seller(saved).model_dump(),
        dispatch=order.dispatch if is_out else None,
    )


async def _lines(session: AsyncSession, bill_id: UUID) -> list[BillLineDetail]:
    statement = (
        select(Product.id, Product.name, OrderLine.quantity, OrderLine.unit, BillLine.price_paise)
        .join(OrderLine, OrderLine.id == BillLine.order_line_id)
        .join(Product, Product.id == OrderLine.product_id)
        .where(BillLine.bill_id == bill_id)
        .order_by(Product.name)
    )
    return [
        BillLineDetail(
            product_id=product_id,
            product_name=name,
            quantity=quantity,
            unit=unit,
            price_paise=price,
            amount_paise=quantity * price,
        )
        for product_id, name, quantity, unit, price in await session.execute(statement)
    ]
