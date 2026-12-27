from collections import defaultdict
from collections.abc import Collection, Sequence
from datetime import date as Day
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Date,
    Select,
    Text,
    and_,
    case,
    cast,
    exists,
    func,
    literal_column,
    or_,
    select,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.operators import ColumnOperators

from app.actions.models import Approval, Proposal
from app.calls.models import Call
from app.calls.selection import CallSelection, between, on_day, selected
from app.calls.who import said_name, who
from app.commerce.models import Order, OrderLine, OrderStage, OrderStep, Product
from app.commerce.repository import named
from app.commerce.schemas import (
    OpenOrders,
    OrderDetail,
    OrderDue,
    OrderFilter,
    OrderLineDetail,
    OrderStepDetail,
)
from app.contacts.models import Contact
from app.core.paging import AnyRow, Slice, paginate
from app.core.schemas import IST
from app.core.search import mentions
from app.evidence.models import FieldValue, ValueStatus
from app.identity.models import User
from app.identity.repository import shown_name
from app.notifications.models import Notification
from app.notifications.repository import by_proposal

_last_step = (
    select(OrderStep.stage)
    .where(OrderStep.order_id == Order.id)
    .order_by(OrderStep.number.desc())
    .limit(1)
    .correlate(Order)
    .scalar_subquery()
)
_stage = func.coalesce(_last_step, OrderStage.TO_PREPARE.value)


def _in_spec(part: str, **shape: ColumnOperators) -> ColumnElement[bool]:
    """Whether the call's playbook has an entry of this shape in that list."""
    pairs = [each for key, value in shape.items() for each in (cast(key, Text), value)]
    entry = func.jsonb_build_array(func.jsonb_build_object(*pairs))
    return Call.playbook_spec.contains(func.jsonb_build_object(cast(part, Text), entry))


# The days that the call's playbook asked for, and that are not what one of its actions takes.
_is_asked_day = and_(
    FieldValue.call_id == Call.id,
    _in_spec("fields", key=FieldValue.field_key, type=cast("date", Text)),
    ~_in_spec("actions", **{"from": FieldValue.field_key}),
)
_checked_day = func.min(cast(FieldValue.value.op("#>>")(literal_column("'{}'")), Date))
_is_checked = FieldValue.status == ValueStatus.VERIFIED
# With several questions about a day, only a key such as needed_by says which one is meant.
_needed_by = (
    select(
        func.coalesce(
            _checked_day.filter(_is_checked, FieldValue.field_key.endswith("_by", autoescape=True)),
            case((func.count() == 1, _checked_day.filter(_is_checked))),
        )
    )
    .where(_is_asked_day)
    .correlate(Call)
    .scalar_subquery()
)
_is_day_unclear = (
    exists().where(_is_asked_day, FieldValue.status == ValueStatus.NEEDS_REVIEW).correlate(Call)
)


def _is_due(due: OrderDue, today: Day) -> ColumnElement[bool]:
    is_open = _stage != OrderStage.HANDED_OVER.value
    return and_(is_open, _needed_by < today if due is OrderDue.LATE else _needed_by == today)


def _today() -> Day:
    return datetime.now(IST).date()


async def orders(session: AsyncSession, query: OrderFilter) -> Slice[OrderDetail]:
    found = await paginate(session, _orders().where(*_chosen(query)), Order.id, query)
    return Slice(await _with_parts(session, found.items), found.next_before)


def _chosen(query: OrderFilter) -> list[ColumnElement[bool]]:
    conditions = [
        *between(Order.created_at, query.first, query.last),
        *selected(CallSelection(playbook=query.playbook, direction=query.direction)),
    ]
    if query.q:
        lines = select(OrderLine.order_id).join(Product, Product.id == OrderLine.product_id)
        ordered = Order.id.in_(lines.where(*named(query.q)))
        conditions.append(or_(*mentions(query.q, Contact.name, said_name), ordered))
    if query.date:
        conditions.append(on_day(Order.created_at, query.date))
    if query.product:
        conditions.append(
            exists().where(OrderLine.order_id == Order.id, OrderLine.product_id == query.product)
        )
    if query.contact:
        conditions.append(Call.contact_id == query.contact)
    if query.message_status:
        conditions.append(
            exists().where(
                Notification.approval_id == Order.approval_id,
                Notification.status == query.message_status,
            )
        )
    if query.stage:
        conditions.append(_stage == query.stage.value)
    if query.due:
        conditions.append(_is_due(query.due, _today()))
    if query.proposal:
        conditions.append(Approval.proposal_id == query.proposal)
    return conditions


async def order(session: AsyncSession, order_id: UUID) -> OrderDetail | None:
    rows = (await session.execute(_orders().where(Order.id == order_id))).all()
    return next(iter(await _with_parts(session, rows)), None)


async def open_orders(session: AsyncSession) -> OpenOrders:
    today = _today()
    each = (
        select(
            _stage.label("stage"),
            _is_due(OrderDue.LATE, today).label("late"),
            _is_due(OrderDue.TODAY, today).label("due_today"),
        )
        .select_from(Order)
        .join(Approval, Approval.id == Order.approval_id)
        .join(Proposal, Proposal.id == Approval.proposal_id)
        .join(Call, Call.id == Proposal.call_id)
        .subquery()
    )
    counts = select(
        *(
            func.count().filter(each.c.stage == stage.value).label(stage.value)
            for stage in (OrderStage.TO_PREPARE, OrderStage.READY)
        ),
        func.count().filter(each.c.late).label("late"),
        func.count().filter(each.c.due_today).label("due_today"),
    )
    return OpenOrders(**(await session.execute(counts)).one()._mapping)


async def lock_order(session: AsyncSession, order_id: UUID) -> Order | None:
    """Steps are added one after the other. The order itself never changes."""
    return await session.get(Order, order_id, with_for_update=True)


async def last_step(session: AsyncSession, order_id: UUID) -> OrderStep | None:
    statement = select(OrderStep).where(OrderStep.order_id == order_id)
    return await session.scalar(statement.order_by(OrderStep.number.desc()).limit(1))


def _orders() -> Select[*tuple[Any, ...]]:
    return (
        select(
            Order.id,
            Order.created_at,
            Approval.proposal_id,
            Call.id.label("call_id"),
            Call.contact_id,
            who.label("contact_name"),
            shown_name.label("approved_by"),
            _stage.label("stage"),
            _needed_by.label("needed_by"),
            _is_day_unclear.label("needed_by_unclear"),
            Approval.final_payload["address"].astext.label("address"),
        )
        .join(Approval, Approval.id == Order.approval_id)
        .join(User, User.id == Approval.decided_by)
        .join(Proposal, Proposal.id == Approval.proposal_id)
        .join(Call, Call.id == Proposal.call_id)
        .outerjoin(Contact, Contact.id == Call.contact_id)
    )


async def _with_parts(session: AsyncSession, orders: Sequence[AnyRow]) -> list[OrderDetail]:
    ids = [order.id for order in orders]
    lines, steps = await _lines(session, ids), await _steps(session, ids)
    messages = await by_proposal(session, [order.proposal_id for order in orders])
    return [
        OrderDetail(
            **order._mapping,
            steps=steps[order.id],
            lines=lines[order.id],
            notifications=messages.get(order.proposal_id, []),
        )
        for order in orders
    ]


async def _steps(
    session: AsyncSession, order_ids: Collection[UUID]
) -> dict[UUID, list[OrderStepDetail]]:
    statement = (
        select(OrderStep, shown_name)
        .join(User, User.id == OrderStep.set_by)
        .where(OrderStep.order_id.in_(order_ids))
        .order_by(OrderStep.number)
    )
    steps = defaultdict(list)
    for step, person in await session.execute(statement):
        steps[step.order_id].append(
            OrderStepDetail(stage=step.stage, set_by=person, created_at=step.created_at)
        )
    return steps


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
