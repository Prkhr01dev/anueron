from collections import defaultdict
from collections.abc import Collection, Sequence
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Select, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.actions.models import Approval, Proposal, ProposalStatus
from app.calls.models import Call
from app.calls.selection import on_day
from app.commerce.models import Order, OrderLine, Product, StockMovement
from app.commerce.schemas import OrderDetail, OrderFilter, OrderLineDetail, ProductFilter
from app.contacts.models import Contact
from app.core.paging import AnyRow, PageRequest, Slice, paginate
from app.core.search import mentions
from app.notifications.models import Notification
from app.notifications.repository import by_proposal


async def lock_catalogue(session: AsyncSession) -> None:
    """One import at a time. Names must be unique across aliases, which no index can check."""
    await session.execute(select(func.pg_advisory_xact_lock(func.hashtext("catalogue"))))


async def catalogue(session: AsyncSession) -> Sequence[Product]:
    return (await session.scalars(select(Product).order_by(Product.name))).all()


async def products(session: AsyncSession, query: ProductFilter) -> Slice[AnyRow]:
    aliases = func.array_to_string(Product.aliases, "\n")
    statement = select(Product.__table__).where(*mentions(query.q, Product.name, aliases))
    if query.in_stock is not None:
        statement = statement.where((Product.available > 0) == query.in_stock)
    return await paginate(session, statement, Product.id, query)


async def product(session: AsyncSession, product_id: UUID) -> Product | None:
    return await session.get(Product, product_id)


async def movements(session: AsyncSession, product_id: UUID, page: PageRequest) -> Slice[AnyRow]:
    statement = (
        select(
            StockMovement.id,
            StockMovement.change,
            StockMovement.reason,
            StockMovement.created_at,
            Approval.proposal_id,
        )
        .outerjoin(Approval, Approval.id == StockMovement.approval_id)
        .where(StockMovement.product_id == product_id)
    )
    return await paginate(session, statement, StockMovement.id, page)


async def products_by_id(
    session: AsyncSession, ids: Collection[UUID], *, lock: bool = False
) -> dict[UUID, Product]:
    """In ID order, so two approvals that lock the same products queue instead of deadlocking."""
    statement = select(Product).where(Product.id.in_(ids)).order_by(Product.id)
    if lock:
        statement = statement.with_for_update().execution_options(populate_existing=True)
    return {product.id: product for product in await session.scalars(statement)}


async def has_similar_proposal(
    session: AsyncSession, proposal: Proposal, product_ids: Collection[UUID]
) -> bool:
    """Same contact and action, a shared product, within a day, and not declined."""
    same_contact = select(Call.contact_id).where(Call.id == proposal.call_id).scalar_subquery()
    day = timedelta(hours=24)
    statement = (
        select(Proposal.id)
        .join(Call, Call.id == Proposal.call_id)
        .where(
            Call.contact_id == same_contact,
            Proposal.id != proposal.id,
            Proposal.action == proposal.action,
            Proposal.status != ProposalStatus.DECLINED,
            Proposal.created_at.between(proposal.created_at - day, proposal.created_at + day),
            or_(
                *(
                    Proposal.payload.contains({"items": [{"product_id": str(product_id)}]})
                    for product_id in product_ids
                )
            ),
        )
        .limit(1)
    )
    return await session.scalar(statement) is not None


async def orders(session: AsyncSession, query: OrderFilter) -> Slice[OrderDetail]:
    ordered = (
        select(func.string_agg(Product.name, "\n"))
        .join(OrderLine, OrderLine.product_id == Product.id)
        .where(OrderLine.order_id == Order.id)
        .scalar_subquery()
    )
    statement = _orders().where(*mentions(query.q, Contact.name, ordered))
    if query.date:
        statement = statement.where(on_day(Order.created_at, query.date))
    if query.message_status:
        statement = statement.where(
            exists().where(
                Notification.approval_id == Order.approval_id,
                Notification.status == query.message_status,
            )
        )
    found = await paginate(session, statement, Order.id, query)
    return Slice(await _with_lines(session, found.items), found.next_before)


async def order(session: AsyncSession, order_id: UUID) -> OrderDetail | None:
    rows = (await session.execute(_orders().where(Order.id == order_id))).all()
    return next(iter(await _with_lines(session, rows)), None)


def _orders() -> Select[*tuple[Any, ...]]:
    return (
        select(Order.id, Order.created_at, Approval.proposal_id, Contact.name.label("contact_name"))
        .join(Approval, Approval.id == Order.approval_id)
        .join(Proposal, Proposal.id == Approval.proposal_id)
        .join(Call, Call.id == Proposal.call_id)
        .outerjoin(Contact, Contact.id == Call.contact_id)
    )


async def _with_lines(session: AsyncSession, orders: Sequence[AnyRow]) -> list[OrderDetail]:
    lines = await _lines(session, [order.id for order in orders])
    messages = await by_proposal(session, [order.proposal_id for order in orders])
    return [
        OrderDetail(
            **order._mapping,
            lines=lines[order.id],
            notifications=messages.get(order.proposal_id, []),
        )
        for order in orders
    ]


async def _lines(
    session: AsyncSession, order_ids: Collection[UUID]
) -> dict[UUID, list[OrderLineDetail]]:
    statement = (
        select(OrderLine, Product.name)
        .join(Product, Product.id == OrderLine.product_id)
        .where(OrderLine.order_id.in_(order_ids))
        .order_by(Product.name)
    )
    lines = defaultdict(list)
    for line, name in await session.execute(statement):
        lines[line.order_id].append(
            OrderLineDetail(
                product_id=line.product_id,
                product_name=name,
                quantity=line.quantity,
                unit=line.unit,
            )
        )
    return lines
