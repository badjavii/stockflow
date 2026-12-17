# ============================================================
"""
@file app/inventory/domain/entities.py
@author Gustavo Morales
@brief Entidad de producto del catálogo.
@details Conserva el precio decimal y protege el saldo de existencias.
@see specs/inventory/RN-08/spec.md
"""
# ============================================================

from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from app.inventory.domain.exceptions import InvalidStockError


# ============================================================
@dataclass(frozen=True)
class Product:
    """
    @brief Representa un producto identificado por UUID.
    @details La inmutabilidad evita cambios de saldo sin validar.
    """

    id: UUID
    name: str
    price: Decimal
    stock: int
    description: str | None = None

    def __post_init__(self) -> None:
        """
        @brief Valida la cantidad de unidades del producto.
        @details Excluye booleanos y fracciones sin convertirlos a enteros.
        @exception InvalidStockError Si el saldo no es un entero no negativo.
        """
        if type(self.stock) is not int or self.stock < 0:
            raise InvalidStockError("Stock must be a non-negative integer")
