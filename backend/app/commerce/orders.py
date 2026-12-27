from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.commerce import order_repository as repository
from app.commerce.models import OrderStage, OrderStep
from app.commerce.schemas import NewOrderStage, OpenOrders, OrderDetail, OrderFilter
from app.core.errors import StaleVersion, found
from app.core.paging import Slice
from app.core.quotas import require_room


async def list_orders(session: AsyncSession, query: OrderFilter) -> Slice[OrderDetail]:
    return await repository.orders(session, query)


async def count_open(session: AsyncSession) -> OpenOrders:
    return await repository.open_orders(session)


async def get_order(session: AsyncSession, order_id: UUID) -> OrderDetail:
    return found(await repository.order(session, order_id), "Order")


async def set_stage(
    session: AsyncSession, order_id: UUID, wanted: NewOrderStage, staff_id: UUID
) -> OrderDetail:
    """Any stage, also an earlier one: whoever pressed the wrong button adds what is right.

    It moves no stock and sends no message. Asking for what is already so changes nothing.
    """
    async with session.begin():
        found(await repository.lock_order(session, order_id), "Order")
        last = await repository.last_step(session, order_id)
        stage, steps = (last.stage, last.number) if last else (OrderStage.TO_PREPARE, 0)
        if wanted.stage is not stage:
            if wanted.seen_steps != steps:
                raise StaleVersion
            await require_room(session, OrderStep)
            session.add(
                OrderStep(order_id=order_id, number=steps + 1, stage=wanted.stage, set_by=staff_id)
            )
            record(session, staff_id, "order.stage_set", order_id, stage=wanted.stage)
    return await get_order(session, order_id)
