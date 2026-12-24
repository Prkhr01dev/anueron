from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.commerce import repository
from app.commerce.schemas import OrderDetail
from app.core.errors import found
from app.core.paging import PageRequest, Slice


async def list_orders(session: AsyncSession, page: PageRequest) -> Slice[OrderDetail]:
    return await repository.orders(session, page)


async def get_order(session: AsyncSession, order_id: UUID) -> OrderDetail:
    return found(await repository.order(session, order_id), "Order")
