# ============================================================
"""
@file app/inventory/application/ports/product_repository.py
@author Gustavo Morales
@brief Puertos de persistencia del catálogo.
@details Las consultas y el alta tienen contratos independientes.
@see specs/inventory/RN-08/plan.md
"""
# ============================================================

from typing import Protocol
from uuid import UUID

from app.inventory.domain.entities import Product


# ============================================================
class ProductReader(Protocol):
    """
    @brief Lectura del catálogo.
    @details Conserva el saldo exacto de cada producto.
    """

    def list_all(self) -> list[Product]:
        """@brief Devuelve el catálogo o una lista vacía."""
        ...

    def get_by_id(self, product_id: UUID) -> Product | None:
        """@brief Busca por UUID y devuelve None si el producto no existe."""
        ...


# ============================================================
class ProductWriter(Protocol):
    """
    @brief Registro de productos nuevos.
    @details La confirmación de la transacción pertenece al adaptador externo.
    """

    def add(self, product: Product) -> None:
        """@brief Registra el producto con el UUID asignado por la aplicación."""
        ...
