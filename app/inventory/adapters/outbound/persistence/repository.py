# ============================================================
"""
@file app/inventory/adapters/outbound/persistence/repository.py
@author Gustavo Morales
@brief Implementación SQLAlchemy de los puertos del catálogo.
@details La transacción pertenece a la operación que aporta la sesión.
@see specs/inventory/RN-08/task.md
"""
# ============================================================

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.inventory.domain.entities import Product

from .mapper import to_domain, to_model
from .models import ProductModel


# ============================================================
class SqlAlchemyProductRepository:
    """
    @brief Consulta y registra productos mediante una sesión inyectada.
    @details Entrega entidades independientes del estado del ORM.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, product: Product) -> None:
        """
        @brief Inserta un producto sin confirmar la transacción.
        @param product Producto con UUID asignado.
        @details El envío inmediato permite detectar restricciones antes del cierre.
        """
        self.session.add(to_model(product))
        self.session.flush()

    def get_by_id(self, product_id: UUID) -> Product | None:
        """@brief Busca el producto por UUID y devuelve None si está ausente."""
        row = self.session.get(ProductModel, product_id)
        return to_domain(row) if row is not None else None

    def list_all(self) -> list[Product]:
        """@brief Recupera el catálogo incluyendo los productos agotados."""
        return [to_domain(row) for row in self.session.scalars(select(ProductModel))]
