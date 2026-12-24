"""Products: importing them, listing them, and finding one by its spoken name."""

import unicodedata
from collections.abc import Iterable, Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.audit.service import record
from app.commerce import repository
from app.commerce.models import Product, StockMovement, StockReason
from app.commerce.schemas import LookupResult, ProductMatch, ProductRow
from app.core.csv_import import ImportReport, drop_duplicates, import_report, read_csv
from app.core.errors import found
from app.core.ids import new_id
from app.core.paging import AnyRow, PageRequest, Slice
from app.core.transactions import add_first

MAX_MATCHES = 5


async def list_products(session: AsyncSession, page: PageRequest) -> Slice[AnyRow]:
    return await repository.products(session, page)


async def list_movements(
    session: AsyncSession, product_id: UUID, page: PageRequest
) -> Slice[AnyRow]:
    found(await repository.product(session, product_id), "Product")
    return await repository.movements(session, product_id, page)


async def import_products(
    session: AsyncSession, body: bytes, owner_id: UUID, *, dry_run: bool
) -> ImportReport:
    rows, invalid = read_csv(body, ProductRow)
    async with session.begin():
        await repository.lock_catalogue(session)
        saved = {name for item in await repository.catalogue(session) for name in _names(item)}
        rows, repeated = drop_duplicates(rows, _names, saved)
        if rows and not dry_run:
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
    return import_report(rows, [*invalid, *repeated], dry_run=dry_run)


async def look_up(session: AsyncSession, spoken_names: Iterable[str]) -> list[LookupResult]:
    products = await repository.catalogue(session)
    return [
        LookupResult(
            spoken=spoken,
            matches=[
                ProductMatch(name=item.name, unit=item.unit, in_stock=item.available > 0)
                for item in _matches(products, spoken)
            ],
        )
        for spoken in spoken_names
    ]


def _product(row: ProductRow) -> Product:
    return Product(name=row.name, aliases=row.aliases, unit=row.unit)


def _matches(products: Sequence[Product], spoken: str) -> list[Product]:
    """An exact name or alias, or else every product whose name contains all the words said."""
    wanted = _comparable(spoken)
    if exact := [item for item in products if wanted in _names(item)]:
        return exact
    words = set(wanted.split())
    close = [item for item in products if any(words <= set(name.split()) for name in _names(item))]
    return close[:MAX_MATCHES] if words else []


def _names(item: Product | ProductRow) -> set[str]:
    return {_comparable(name) for name in (item.name, *item.aliases)}


def _comparable(name: str) -> str:
    """Ignores case, spacing and punctuation. Hindi vowel signs are marks, so they are kept."""
    plain = unicodedata.normalize("NFKC", name).casefold()
    return " ".join(
        "".join(" " if unicodedata.category(char)[0] in "PZ" else char for char in plain).split()
    )
