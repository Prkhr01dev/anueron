"""Orders, the products in them, and the people behind them."""

from collections.abc import Collection, Sequence
from datetime import date as Day
from typing import Any
from uuid import UUID

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Approval, Proposal
from app.calls.models import Call
from app.calls.selection import CallSelection, between, day_of, selected
from app.commerce.models import Order, OrderLine, Product, StockMovement, StockReason
from app.contacts.models import Contact
from app.contacts.repository import first_called, may_be_called, stopped
from app.core.paging import AnyRow


def _orders(about: CallSelection) -> Select[*tuple[Any, ...]]:
    """Every order with its call, so that a filter on calls also holds for orders."""
    return (
        select()
        .select_from(Order)
        .join(Approval, Approval.id == Order.approval_id)
        .join(Proposal, Proposal.id == Approval.proposal_id)
        .join(Call, Call.id == Proposal.call_id)
        .where(*selected(about))
    )


async def orders(session: AsyncSession, about: CallSelection, first: Day, last: Day) -> int:
    statement = _orders(about).add_columns(func.count())
    return await session.scalar(statement.where(*between(Order.created_at, first, last))) or 0


async def most_ordered(
    session: AsyncSession,
    about: CallSelection,
    first_before: Day,
    first: Day,
    last: Day,
    limit: int,
) -> Sequence[AnyRow]:
    """One row for each unit a product was ordered in, so no sum mixes units."""
    now = and_(*between(Order.created_at, first, None))
    # An order names a product once, so counting the lines counts the orders.
    orders = func.count().filter(now).label("orders")
    quantity = func.sum(OrderLine.quantity)
    statement = (
        _orders(about)
        .join(OrderLine, OrderLine.order_id == Order.id)
        .join(Product, Product.id == OrderLine.product_id)
        .add_columns(
            Product.id,
            Product.name,
            OrderLine.unit,
            Product.unit.label("stock_unit"),
            Product.available,
            orders,
            func.coalesce(quantity.filter(now), 0).label("quantity"),
            func.coalesce(quantity.filter(~now), 0).label("previous_quantity"),
        )
        .where(*between(Order.created_at, first_before, last))
        .group_by(Product.id, OrderLine.unit)
        .having(func.count().filter(now) > 0)
        .order_by(orders.desc(), Product.name, OrderLine.unit)
        .limit(limit)
    )
    return (await session.execute(statement)).all()


async def pace(
    session: AsyncSession, first: Day, last: Day, product_ids: Collection[UUID] | None = None
) -> Sequence[AnyRow]:
    """What orders took from the stock on these days. It is the ledger, so whatever the filters."""
    day = day_of(StockMovement.created_at)
    taken = [StockMovement.reason == StockReason.ORDER]
    first_ever = (
        select(func.min(day))
        .where(StockMovement.product_id == Product.id, *taken)
        .correlate(Product)
        .scalar_subquery()
    )
    statement = (
        select(
            Product.id,
            Product.name,
            Product.unit,
            Product.available,
            (-func.sum(StockMovement.change)).label("taken"),
            func.count(day.distinct()).label("order_days"),
            first_ever.label("first_ever"),
        )
        .join(StockMovement, StockMovement.product_id == Product.id)
        .where(*taken, *between(StockMovement.created_at, first, last))
        .group_by(Product.id)
        .order_by(Product.name)
    )
    if product_ids is not None:
        statement = statement.where(Product.id.in_(product_ids))
    return (await session.execute(statement)).all()


async def empty_products(session: AsyncSession) -> int:
    statement = select(func.count()).select_from(Product).where(Product.available == 0)
    return await session.scalar(statement) or 0


_PERSON = (
    Contact.id,
    Contact.name,
    Contact.phone_last4,
    may_be_called.label("may_be_called"),
)


async def best_customers(
    session: AsyncSession,
    about: CallSelection,
    first_before: Day,
    first: Day,
    last: Day,
    limit: int,
) -> Sequence[AnyRow]:
    now = and_(*between(Order.created_at, first, None))
    orders = func.count().filter(now).label("orders")
    last_ordered_on = func.max(day_of(Order.created_at)).label("last_ordered_on")
    statement = (
        _orders(about)
        .join(Contact, Contact.id == Call.contact_id)
        .add_columns(
            *_PERSON,
            orders,
            func.count().filter(~now).label("previous_orders"),
            last_ordered_on,
        )
        .where(*between(Order.created_at, first_before, last))
        .group_by(Contact.id)
        .having(func.count().filter(now) > 0)
        .order_by(orders.desc(), last_ordered_on.desc(), Contact.id)
        .limit(limit)
    )
    return (await session.execute(statement)).all()


async def quiet_customers(
    session: AsyncSession, first: Day, today: Day, limit: int
) -> Sequence[AnyRow]:
    """Ordered on two days or more, all before `first`, and by now overdue for another order.

    Overdue means longer than the median gap between their own orders.
    """
    ordered_on = day_of(Order.created_at).label("day")
    days = (
        _orders(CallSelection())
        .add_columns(Call.contact_id, ordered_on, func.count().label("orders"))
        .where(Call.contact_id.is_not(None))
        .group_by(Call.contact_id, ordered_on)
        .subquery()
    )
    before = func.lag(days.c.day).over(partition_by=days.c.contact_id, order_by=days.c.day)
    gaps = select(days, (days.c.day - before).label("gap")).subquery()
    usual_gap = func.percentile_cont(0.5).within_group(gaps.c.gap)
    last_day = func.max(gaps.c.day)
    history = (
        select(
            gaps.c.contact_id,
            func.sum(gaps.c.orders).label("orders"),
            last_day.label("last_ordered_on"),
            usual_gap.label("usual_gap"),
        )
        .group_by(gaps.c.contact_id)
        .having(func.count() >= 2, last_day < first, today - last_day > usual_gap)
        .subquery()
    )
    statement = (
        select(
            *_PERSON,
            history.c.orders,
            history.c.last_ordered_on,
            history.c.usual_gap,
            func.count().over().label("of"),
        )
        .join(history, history.c.contact_id == Contact.id)
        .order_by(history.c.orders.desc(), history.c.last_ordered_on.desc(), Contact.id)
        .limit(limit)
    )
    return (await session.execute(statement)).all()


async def new_and_stopped(
    session: AsyncSession, first_before: Day, last_before: Day, first: Day, last: Day
) -> AnyRow:
    is_new, was_new = first_called(first, last), first_called(first_before, last_before)
    has_stopped, had_stopped = stopped(first, last), stopped(first_before, last_before)
    statement = select(
        func.count().filter(is_new).label("new_callers"),
        func.count().filter(was_new).label("previous_new_callers"),
        func.count().filter(has_stopped).label("opt_outs"),
        func.count().filter(had_stopped).label("previous_opt_outs"),
    ).select_from(Contact)
    return (
        await session.execute(statement.where(or_(is_new, was_new, has_stopped, had_stopped)))
    ).one()
