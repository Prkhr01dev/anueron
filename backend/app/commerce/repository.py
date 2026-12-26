from collections import defaultdict
from collections.abc import Collection, Sequence
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, Select, cast, column, exists, func, or_, select, true
from sqlalchemy.dialects.postgresql import JSONB, JSONPATH
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.actions.models import Approval, Proposal, ProposalStatus
from app.calls.models import Call
from app.calls.selection import CallSelection, between, on_day, selected
from app.calls.who import said_name, who
from app.commerce.models import Order, OrderLine, Product, StockMovement
from app.commerce.schemas import (
    OrderDetail,
    OrderFilter,
    OrderLineDetail,
    ProductFilter,
    WaitingRequest,
)
from app.contacts.models import Contact
from app.contacts.repository import may_be_called
from app.core.paging import AnyRow, PageRequest, Slice, paginate
from app.core.search import mentions
from app.core.tenancy import lock_for_business
from app.notifications.models import Notification
from app.notifications.repository import by_proposal
from app.runs.schemas import PlannedPerson

# A run takes no more people than this.
MOST_WAITING = 500


async def lock_catalogue(session: AsyncSession) -> None:
    """One import at a time. Names must be unique across aliases, which no index can check."""
    await lock_for_business(session, "catalogue")


async def catalogue(session: AsyncSession) -> Sequence[Product]:
    return (await session.scalars(select(Product).order_by(Product.name))).all()


async def products(session: AsyncSession, query: ProductFilter) -> Slice[AnyRow]:
    statement = select(Product.__table__).where(*_named(query.q))
    if query.id:
        statement = statement.where(Product.id.in_(query.id))
    if query.in_stock is not None:
        statement = statement.where((Product.available > 0) == query.in_stock)
    return await paginate(session, statement, Product.id, query)


def _named(q: str | None) -> Sequence[ColumnElement[bool]]:
    return mentions(q, Product.name, func.array_to_string(Product.aliases, "\n"))


def asks_for(q: str) -> ColumnElement[bool]:
    """Requests for a product with this name or alias.

    Goes through the requests once. Asking for each of them in turn takes seconds on long lists.
    """
    request = aliased(Proposal)
    path = cast("$.items[*].product_id", JSONPATH)
    # PostgreSQL gives no rows for a payload of another form, or with a product still unknown.
    asked = func.jsonb_path_query(request.payload, path).table_valued(column("id", JSONB))
    asked = asked.render_derived()
    found = (
        select(request.id)
        .join(asked, true())
        .join(Product, func.to_jsonb(Product.id) == asked.c.id)
        .where(*_named(q))
    )
    return Proposal.id.in_(found)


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


async def waiting(session: AsyncSession, product_id: UUID) -> list[WaitingRequest]:
    """The oldest first: they have waited longest."""
    statement = (
        select(
            Proposal.id,
            Proposal.payload,
            Proposal.created_at,
            Contact.id.label("contact_id"),
            Contact.name,
            Contact.kind,
            Contact.phone_last4,
            may_be_called.label("can_call"),
        )
        .join(Call, Call.id == Proposal.call_id)
        .outerjoin(Contact, Contact.id == Call.contact_id)
        .where(
            Proposal.action == "create_order",
            Proposal.status.in_((ProposalStatus.READY, ProposalStatus.NEEDS_REVIEW)),
            Proposal.payload.contains({"items": [{"product_id": str(product_id)}]}),
        )
        .order_by(Proposal.id)
        .limit(MOST_WAITING)
    )
    return [
        WaitingRequest(
            proposal_id=row.id,
            quantity=_asked(row.payload, product_id),
            contact=PlannedPerson(
                id=row.contact_id, name=row.name, kind=row.kind, phone_last4=row.phone_last4
            )
            if row.contact_id
            else None,
            can_call=bool(row.contact_id and row.can_call),
            created_at=row.created_at,
        )
        for row in await session.execute(statement)
    ]


def _asked(payload: dict[str, Any], product_id: UUID) -> int | None:
    """Null when a person must still fill it in."""
    amounts = [
        item.get("quantity")
        for item in payload["items"]
        if item.get("product_id") == str(product_id)
    ]
    whole = [amount for amount in amounts if isinstance(amount, int)]
    return sum(whole) if len(whole) == len(amounts) else None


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
    statement = _orders().where(
        *between(Order.created_at, query.first, query.last),
        *selected(CallSelection(playbook=query.playbook, direction=query.direction)),
    )
    if query.q:
        lines = select(OrderLine.order_id).join(Product, Product.id == OrderLine.product_id)
        ordered = Order.id.in_(lines.where(*_named(query.q)))
        statement = statement.where(or_(*mentions(query.q, Contact.name, said_name), ordered))
    if query.date:
        statement = statement.where(on_day(Order.created_at, query.date))
    if query.product:
        statement = statement.where(
            exists().where(OrderLine.order_id == Order.id, OrderLine.product_id == query.product)
        )
    if query.contact:
        statement = statement.where(Call.contact_id == query.contact)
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
        select(Order.id, Order.created_at, Approval.proposal_id, who.label("contact_name"))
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
