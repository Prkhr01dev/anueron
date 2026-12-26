import re
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    MetaData,
    Table,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.ids import new_id
from app.core.tenancy import BusinessSession

JsonObject = dict[str, object]


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )
    type_annotation_map = {  # noqa: RUF012 - SQLAlchemy reads this as a plain class attribute
        datetime: DateTime(timezone=True),
        str: Text(),
        # A missing value is SQL NULL, so NOT NULL and CHECK rules see it; never JSON null.
        JsonObject: JSONB(none_as_null=True),
    }

    def __init_subclass__(cls, **options: object) -> None:
        super().__init_subclass__(**options)
        if issubclass(cls, BusinessOwned) and isinstance(cls.__table__, Table):
            _keep_within_business(cls.__table__)


class BusinessOwned:
    """Whose row it is. The database fills it in, so no code passes a business around.

    The table's migration must call `give_to_business`, which adds the policy that hides the row
    from every other business.
    """

    business_id: Mapped[UUID] = mapped_column(
        ForeignKey("businesses.id"),
        server_default=text("(current_setting('app.business_id'::text))::uuid"),
        sort_order=98,
    )


def _keep_within_business(table: Table) -> None:
    """A foreign key check ignores row-level security, so each one gets a twin with the business.

    Then an ID that belongs to another business is refused exactly like one that does not exist.
    """
    if "id" in table.c:
        # What the twins point at, and the index that the policy needs.
        table.append_constraint(UniqueConstraint("business_id", "id"))
    else:
        table.append_constraint(Index(None, "business_id"))
    for constraint in list(table.foreign_key_constraints):
        for key in constraint.elements:
            target, _, column = key.target_fullname.rpartition(".")
            if column == "id" and target != "businesses":
                table.append_constraint(
                    ForeignKeyConstraint(
                        ["business_id", key.parent.name],
                        [f"{target}.business_id", f"{target}.id"],
                        ondelete=constraint.ondelete,
                    )
                )


class Entity(BusinessOwned):
    """Columns every ordinary table shares."""

    id: Mapped[UUID] = mapped_column(primary_key=True, default=new_id, sort_order=-1)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now(), sort_order=99)


def enum_type(values: type[StrEnum]) -> Enum:
    """VARCHAR plus CHECK. Unlike a native enum, its values can change inside a transaction."""
    return Enum(
        values,
        name=re.sub(r"(?<!^)(?=[A-Z])", "_", values.__name__).lower(),
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [member.value for member in members],
    )


def create_engine(url: str) -> AsyncEngine:
    return create_async_engine(url, pool_pre_ping=True)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, sync_session_class=BusinessSession)
