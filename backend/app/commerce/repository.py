from collections.abc import Collection, Sequence
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, and_, cast, column, func, or_, select, true
from sqlalchemy.dialects.postgresql import JSONB, JSONPATH
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.actions.models import Approval, Proposal, ProposalStatus
from app.calls.models import Call
from app.commerce.models import Product, StockMovement
from app.commerce.schemas import ProductFilter, WaitingPeople, WaitingRequest
from app.contacts.models import Contact
from app.contacts.repository import may_be_called
from app.core.paging import AnyRow, PageRequest, Slice, paginate
from app.core.search import mentions
from app.core.tenancy import lock_for_business
from app.runs.schemas import PlannedPerson

# A run takes no more people than this.
MOST_IN_RUN = 500


async def lock_catalogue(session: AsyncSession) -> None:
    """One import at a time. Names must be unique across aliases, which no index can check."""
    await lock_for_business(session, "catalogue")


async def catalogue(session: AsyncSession) -> Sequence[Product]:
    return (await session.scalars(select(Product).order_by(Product.name))).all()


async def products(session: AsyncSession, query: ProductFilter) -> Slice[AnyRow]:
    statement = select(Product.__table__).where(*named(query.q))
    if query.id:
        statement = statement.where(Product.id.in_(query.id))
    if query.in_stock is not None:
        statement = statement.where((Product.available > 0) == query.in_stock)
    return await paginate(session, statement, Product.id, query)


def named(q: str | None) -> Sequence[ColumnElement[bool]]:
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
        .where(*named(q))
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


def _waits_for(product_id: UUID) -> ColumnElement[bool]:
    return and_(
        Proposal.action == "create_order",
        Proposal.status.in_((ProposalStatus.READY, ProposalStatus.NEEDS_REVIEW)),
        Proposal.payload.contains({"items": [{"product_id": str(product_id)}]}),
    )


async def waiting(
    session: AsyncSession, product_id: UUID, page: PageRequest
) -> Slice[WaitingRequest]:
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
        .where(_waits_for(product_id))
    )
    saved = await paginate(session, statement, Proposal.id, page, oldest_first=True)
    requests = [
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
        for row in saved.items
    ]
    return Slice(requests, saved.next_before)


async def waiting_to_call(session: AsyncSession, product_id: UUID) -> WaitingPeople:
    """Each person once, however often they asked, and only those an AI may call."""
    asked = (
        select(Call.contact_id, func.min(Proposal.created_at).label("since"))
        .join(Proposal, Proposal.call_id == Call.id)
        .where(_waits_for(product_id))
        .group_by(Call.contact_id)
        .subquery()
    )
    statement = (
        select(
            Contact.id,
            Contact.name,
            Contact.kind,
            Contact.phone_last4,
            func.count().over().label("count"),
        )
        .join(asked, asked.c.contact_id == Contact.id)
        .where(may_be_called)
        .order_by(asked.c.since, Contact.id)
        .limit(MOST_IN_RUN)
    )
    rows = (await session.execute(statement)).all()
    return WaitingPeople(
        count=rows[0].count if rows else 0,
        items=[PlannedPerson.model_validate(row, from_attributes=True) for row in rows],
    )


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
