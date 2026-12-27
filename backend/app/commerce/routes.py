from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.commerce import catalogue, orders
from app.commerce.models import Product
from app.commerce.schemas import (
    LookupRequest,
    LookupResult,
    MovementDetail,
    NewOrderStage,
    NewPrice,
    OpenOrders,
    OrderDetail,
    OrderFilter,
    ProductDetail,
    ProductFilter,
    ProductRow,
    StockArrival,
    WaitingPeople,
    WaitingRequest,
)
from app.core.csv_import import CsvBody, read_csv
from app.core.deps import SessionDep
from app.core.imports import ImportReport, RowsToImport, check_given
from app.core.limits import ClientIp, LimitsDep
from app.core.paging import AnyRow, Page, PageQuery, Slice
from app.identity.access import Owner, Staff, voice_agent

router = APIRouter(tags=["catalogue and orders"])


def limit_lookups(ip: ClientIp, limits: LimitsDep) -> None:
    limits.lookup_by_ip.hit(ip)


@router.get("/products", response_model=Page[ProductDetail])
async def list_products(
    _: Staff, session: SessionDep, query: Annotated[ProductFilter, Query()]
) -> Slice[AnyRow]:
    return await catalogue.list_products(session, query)


@router.post("/products/import")
async def import_products(
    owner: Owner, body: CsvBody, session: SessionDep, dry_run: bool = False
) -> ImportReport:
    sheet = read_csv(body, ProductRow)
    return await catalogue.import_products(session, sheet, owner.id, dry_run=dry_run)


@router.post("/products/import/rows")
async def import_product_rows(
    owner: Owner, sent: RowsToImport, session: SessionDep, dry_run: bool = False
) -> ImportReport:
    sheet = check_given(sent, ProductRow)
    return await catalogue.import_products(session, sheet, owner.id, dry_run=dry_run)


@router.get("/products/{product_id}/movements", response_model=Page[MovementDetail])
async def list_movements(
    product_id: UUID, _: Staff, session: SessionDep, page: PageQuery
) -> Slice[AnyRow]:
    return await catalogue.list_movements(session, product_id, page)


@router.post("/products/{product_id}/stock", response_model=ProductDetail)
async def add_stock(
    product_id: UUID, arrival: StockArrival, staff: Staff, session: SessionDep
) -> Product:
    return await catalogue.add_stock(session, product_id, arrival, staff.id)


@router.put("/products/{product_id}/price", response_model=ProductDetail)
async def set_price(
    product_id: UUID, wanted: NewPrice, owner: Owner, session: SessionDep
) -> Product:
    return await catalogue.set_price(session, product_id, wanted, owner.id)


@router.get("/products/{product_id}/waiting", response_model=Page[WaitingRequest])
async def list_waiting(
    product_id: UUID, _: Staff, session: SessionDep, page: PageQuery
) -> Slice[WaitingRequest]:
    """The oldest first."""
    return await catalogue.list_waiting(session, product_id, page)


@router.get("/products/{product_id}/waiting/people")
async def list_waiting_people(product_id: UUID, _: Staff, session: SessionDep) -> WaitingPeople:
    """Whom an AI may call back about it, as many as one run takes."""
    return await catalogue.waiting_to_call(session, product_id)


@router.get("/orders", response_model=Page[OrderDetail])
async def list_orders(
    _: Staff, session: SessionDep, query: Annotated[OrderFilter, Query()]
) -> Slice[OrderDetail]:
    return await orders.list_orders(session, query)


# Before `/{order_id}`, which would take its name for an ID.
@router.get("/orders/open")
async def count_open_orders(_: Staff, session: SessionDep) -> OpenOrders:
    return await orders.count_open(session)


@router.get("/orders/{order_id}")
async def get_order(order_id: UUID, _: Staff, session: SessionDep) -> OrderDetail:
    return await orders.get_order(session, order_id)


@router.post("/orders/{order_id}/steps")
async def set_order_stage(
    order_id: UUID, wanted: NewOrderStage, staff: Staff, session: SessionDep
) -> OrderDetail:
    return await orders.set_stage(session, order_id, wanted, staff.id)


@router.post("/voice/products/lookup", dependencies=[Depends(voice_agent), Depends(limit_lookups)])
async def look_up_products(request: LookupRequest, session: SessionDep) -> list[LookupResult]:
    return await catalogue.look_up_for_agent(session, request)
