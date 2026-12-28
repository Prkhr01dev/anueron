from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.commerce import order_repository as repository
from app.commerce.models import Dispatch, OrderStage, OrderStep
from app.commerce.schemas import (
    DispatchSuggestions,
    HowItLeft,
    NewDispatch,
    NewOrderStage,
    OpenOrders,
    OrderDetail,
    OrderFilter,
)
from app.core.errors import Conflict, InvalidInput, StaleVersion, found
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
    if (wanted.stage is OrderStage.HANDED_OVER) != (wanted.dispatch is not None):
        raise InvalidInput("dispatch: say how it left when it is handed over, and only then")
    async with session.begin():
        found(await repository.lock_order(session, order_id), "Order")
        last = await repository.last_step(session, order_id)
        stage, steps = (last.stage, last.number) if last else (OrderStage.TO_PREPARE, 0)
        if wanted.dispatch and stage is OrderStage.HANDED_OVER:
            # A colleague was first. Saying "saved" would lose what this person typed.
            saved = await repository.last_dispatch(session, order_id)
            if saved is None or any(
                getattr(saved, name) != given for name, given in wanted.dispatch
            ):
                raise StaleVersion
        if wanted.stage is not stage:
            if wanted.seen_steps != steps:
                raise StaleVersion
            await require_room(session, OrderStep)
            session.add(
                OrderStep(order_id=order_id, number=steps + 1, stage=wanted.stage, set_by=staff_id)
            )
            record(session, staff_id, "order.stage_set", order_id, stage=wanted.stage)
            if wanted.dispatch:
                sent = await repository.count_dispatches(session, order_id)
                await _add_dispatch(session, order_id, sent + 1, wanted.dispatch, staff_id)
    return await get_order(session, order_id)


async def set_dispatch(
    session: AsyncSession, order_id: UUID, wanted: NewDispatch, staff_id: UUID
) -> OrderDetail:
    """Corrects how a handed-over order left, or adds it where nobody was asked."""
    async with session.begin():
        found(await repository.lock_order(session, order_id), "Order")
        last = await repository.last_step(session, order_id)
        if last is None or last.stage is not OrderStage.HANDED_OVER:
            raise Conflict("This order is not handed over.")
        sent = await repository.count_dispatches(session, order_id)
        if wanted.seen_dispatches != sent:
            raise StaleVersion
        await _add_dispatch(session, order_id, sent + 1, wanted, staff_id)
    return await get_order(session, order_id)


async def suggest_dispatch(session: AsyncSession) -> DispatchSuggestions:
    return await repository.dispatch_suggestions(session)


async def _add_dispatch(
    session: AsyncSession, order_id: UUID, number: int, how: HowItLeft, staff_id: UUID
) -> None:
    await require_room(session, Dispatch)
    details = how.model_dump(include=set(HowItLeft.model_fields))
    session.add(Dispatch(order_id=order_id, number=number, set_by=staff_id, **details))
    record(session, staff_id, "order.dispatch_set", order_id, way=how.way)
