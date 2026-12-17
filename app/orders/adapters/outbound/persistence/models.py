# ============================================================
"""
@file app/orders/adapters/outbound/persistence/models.py
@author Marco Girotto, Gustavo Morales, Javier Otero
@brief Modelos ORM SQLAlchemy para persistencia de pedidos y líneas.

@details Define las tablas orders y order_items sobre la Base declarativa
         compartida de app.infrastructure.database, incorporando marcas
         temporales en UTC, clave foránea hacia products.id y restricciones
         CHECK alineadas con las reglas de dominio.

@see specs/orders/spec.md
@see specs/integration/spec.md
@see alembic/versions/508bfd71d702_create_orders_tables.py
"""
# ============================================================

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.identity.adapters.outbound.persistence.models import UserModel
from app.infrastructure.database import Base


def _utc_now() -> datetime:
    """@brief Devuelve la marca temporal actual en UTC consciente de zona horaria."""
    return datetime.now(timezone.utc)


# ============================================================
# Modelos ORM de Orders
# ============================================================


class OrderModel(Base):
    """
    @brief Modelo SQLAlchemy para la tabla PostgreSQL orders (RF-07 a RF-10).
    """

    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')",
            name="ck_orders_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    customer_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(UserModel.id),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="DRAFT",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )

    items: Mapped[list["OrderItemModel"]] = relationship(
        "OrderItemModel",
        back_populates="order",
        cascade="all, delete-orphan",
    )


class OrderItemModel(Base):
    """
    @brief Modelo SQLAlchemy para la tabla PostgreSQL order_items (RF-08, RN-01, RN-06).
    """

    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_order_items_quantity_positive"),
        CheckConstraint(
            "unit_price > 0 AND unit_price <> 'NaN'::numeric AND unit_price <= 9999999999.99",
            name="ck_order_items_unit_price_positive",
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    order_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("orders.id", ondelete="CASCADE"),
        nullable=False,
    )
    product_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("products.id", name="fk_order_items_product_id_products"),
        nullable=False,
    )
    unit_price: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )
    tax_rate: Mapped[Decimal] = mapped_column(
        Numeric(5, 4),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    order: Mapped["OrderModel"] = relationship(
        "OrderModel",
        back_populates="items",
    )


## @brief Índice explícito sobre order_id consistente con la migración 508bfd71d702.
Index("ix_order_items_order_id", OrderItemModel.order_id)
