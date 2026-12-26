from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.commerce import repository
from app.commerce.schemas import OrderDetail, OrderFilter
from app.core.errors import found
from app.core.paging import Slice


async def list_orders(session: AsyncSession, query: OrderFilter) -> Slice[OrderDetail]:
    return await repository.orders(session, query)


async def get_order(session: AsyncSession, order_id: UUID) -> OrderDetail:
    return found(await repository.order(session, order_id), "Order")
