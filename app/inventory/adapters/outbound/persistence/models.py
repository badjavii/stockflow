# ============================================================
"""
@file app/inventory/adapters/outbound/persistence/models.py
@author Gustavo Morales
@brief Mapeo relacional del catálogo.
@details Mantiene la definición SQL fuera del dominio.
@see specs/inventory/RN-08/plan.md
"""
# ============================================================

from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, Numeric, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


class ProductModel(Base):
    """
    @brief Representación de un producto en PostgreSQL.
    @details La restricción de saldo protege también las escrituras directas.
    """

    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("stock >= 0", name="ck_products_stock_nonnegative"),
        CheckConstraint(
            "price > 0 AND price <> 'NaN'::numeric AND price <= 9999999999.99",
            name="ck_products_price_positive",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    stock: Mapped[int]
