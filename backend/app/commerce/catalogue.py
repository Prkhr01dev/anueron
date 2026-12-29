"""Products: importing them, listing them, and finding one by its spoken name."""

import asyncio
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.commerce import repository
from app.commerce.models import Product, StockMovement, StockReason
from app.commerce.schemas import (
    LookupRequest,
    LookupResult,
    NewPrice,
    ProductFilter,
    ProductMatch,
    ProductRow,
    StockArrival,
    WaitingPeople,
    WaitingRequest,
)
from app.core.errors import Conflict, found
from app.core.ids import new_id
from app.core.imports import CheckedRows, ImportReport, drop_duplicates, import_report
from app.core.money import in_rupees
from app.core.paging import AnyRow, PageRequest, Slice
from app.core.quotas import require_room
from app.core.tenancy import across_businesses, acting_for
from app.core.text import comparable
from app.core.transactions import add_first
from app.core.words import sounds_like, word_forms
from app.identity.repository import is_business, only_business

MAX_MATCHES = 5


async def list_products(session: AsyncSession, query: ProductFilter) -> Slice[AnyRow]:
    return await repository.products(session, query)


async def list_movements(
    session: AsyncSession, product_id: UUID, page: PageRequest
) -> Slice[AnyRow]:
    found(await repository.product(session, product_id), "Product")
    return await repository.movements(session, product_id, page)


async def add_stock(
    session: AsyncSession, product_id: UUID, arrival: StockArrival, staff_id: UUID
) -> Product:
    async with session.begin():
        products = await repository.products_by_id(session, [product_id], lock=True)
        product = found(products.get(product_id), "Product")
        if product.available != arrival.seen_available:
            raise Conflict("The stock changed. Look at it again before you add to it.")
        movement = StockMovement(
            product_id=product_id,
            change=arrival.added,
            reason=StockReason.ADJUSTMENT,
            entered_by=staff_id,
        )
        session.add(movement)
        record(session, staff_id, "product.stock_added", product_id, added=arrival.added)
        await session.flush()
        await session.refresh(product)
    return product


async def set_price(
    session: AsyncSession, product_id: UUID, wanted: NewPrice, owner_id: UUID
) -> Product:
    async with session.begin():
        products = await repository.products_by_id(session, [product_id], lock=True)
        product = found(products.get(product_id), "Product")
        before = product.price_paise
        if before != wanted.seen_price_paise:
            raise Conflict("The price changed. Look at it again before you set it.")
        if before != wanted.price:
            product.price_paise = wanted.price
            record(
                session,
                owner_id,
                "product.price_set",
                product_id,
                from_paise=before,
                to_paise=wanted.price,
            )
    return product


async def list_waiting(
    session: AsyncSession, product_id: UUID, page: PageRequest
) -> Slice[WaitingRequest]:
    found(await repository.product(session, product_id), "Product")
    return await repository.waiting(session, product_id, page)


async def waiting_to_call(session: AsyncSession, product_id: UUID) -> WaitingPeople:
    found(await repository.product(session, product_id), "Product")
    return await repository.waiting_to_call(session, product_id)


async def import_products(
    session: AsyncSession, sheet: CheckedRows[ProductRow], owner_id: UUID, *, dry_run: bool
) -> ImportReport:
    async with session.begin():
        await repository.lock_catalogue(session)
        saved = {name for item in await repository.catalogue(session) for name in _names(item)}
        rows, repeated = drop_duplicates(sheet.valid, _names, saved)
        if rows and not dry_run:
            await require_room(session, Product, len(rows))
            products = [_product(row.data) for row in rows]
            await add_first(session, *products)
            session.add_all(
                StockMovement(
                    product_id=product.id,
                    change=row.data.stock,
                    reason=StockReason.OPENING_STOCK,
                    imported_by=owner_id,
                )
                for row, product in zip(rows, products, strict=True)
                if row.data.stock
            )
            record(session, owner_id, "product.imported", new_id(), count=len(rows))
    return import_report(rows, [*sheet.errors, *repeated], dry_run=dry_run)


async def look_up_for_agent(session: AsyncSession, request: LookupRequest) -> list[LookupResult]:
    """Nobody is signed in, so the tool says whose call it is. Any doubt gets no answer."""
    async with session.begin(), across_businesses(session):
        business_id = request.business
        if business_id is None:
            business_id = await only_business(session)
        elif not await is_business(session, business_id):
            business_id = None
    with acting_for(found(business_id, "Business")):
        return await look_up(session, request.names)


async def look_up(session: AsyncSession, spoken_names: Sequence[str]) -> list[LookupResult]:
    products = await repository.catalogue(session)
    matches = await asyncio.to_thread(_matches, products, spoken_names)
    return [
        LookupResult(
            spoken=spoken,
            matches=[
                ProductMatch(
                    name=item.name,
                    unit=item.unit,
                    price=in_rupees(item.price_paise) if item.price_paise else None,
                    in_stock=item.available > 0,
                )
                for item in items
            ],
        )
        for spoken, items in zip(spoken_names, matches, strict=True)
    ]


async def find_products(session: AsyncSession, spoken: str) -> list[Product]:
    products = await repository.catalogue(session)
    [matches] = await asyncio.to_thread(_matches, products, [spoken])
    return matches


async def sounding_like(session: AsyncSession, spoken: str) -> list[Product]:
    """Every product with a name in which each spoken word can be heard, in any script."""
    products = await repository.catalogue(session)
    words = spoken.split()
    return await asyncio.to_thread(
        lambda: [
            item
            for item in products
            if any(
                all(any(sounds_like(word, part) for part in name.split()) for word in words)
                for name in (item.name, *item.aliases)
            )
        ]
    )


def _product(row: ProductRow) -> Product:
    return Product(name=row.name, aliases=row.aliases, unit=row.unit, price_paise=row.price)


def _matches(products: Sequence[Product], spoken_names: Sequence[str]) -> list[list[Product]]:
    """For each name. Preparing a large catalogue takes a while, so it happens once, in a thread."""
    named = [(item, _names(item)) for item in products]
    return [_matching(named, comparable(spoken)) for spoken in spoken_names]


def _matching(named: Sequence[tuple[Product, set[str]]], wanted: str) -> list[Product]:
    """An exact name or alias, also spaced otherwise or in the plural.

    Without one, every name with all the words said.
    """
    if exact := [item for item, names in named if wanted in names]:
        return exact
    # Speech recognition writes "bedsheet" and "bed sheet" alike.
    joined = wanted.replace(" ", "")
    if joined and (
        spaced := [
            item for item, names in named if any(name.replace(" ", "") == joined for name in names)
        ]
    ):
        return spaced
    words = [word_forms(word) for word in wanted.split()]
    if not words:
        return []
    forms = [
        (item, [[word_forms(word) for word in name.split()] for name in names])
        for item, names in named
    ]
    if same := [item for item, names in forms if any(_same(words, name) for name in names)]:
        return same
    close = [item for item, names in forms if any(_within(words, name) for name in names)]
    return close[:MAX_MATCHES]


def _same(words: Sequence[frozenset[str]], name: Sequence[frozenset[str]]) -> bool:
    return len(words) == len(name) and all(map(frozenset.__and__, words, name))


def _within(words: Sequence[frozenset[str]], name: Sequence[frozenset[str]]) -> bool:
    return all(any(word & part for part in name) for word in words)


def _names(item: Product | ProductRow) -> set[str]:
    return {comparable(name) for name in (item.name, *item.aliases)}
