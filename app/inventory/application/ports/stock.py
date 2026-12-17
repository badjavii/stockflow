# ============================================================
"""
@file app/inventory/application/ports/stock.py
@author Gustavo Morales, Javier Otero
@brief Puerto de lectura y escritura de existencias y precios del catálogo.
@details Permite consultar saldos y precios autoritativos sin cargar todo el catálogo.
@see specs/inventory/RF-05/task.md
@see specs/integration/spec.md
"""
# ============================================================

from decimal import Decimal
from typing import Protocol
from uuid import UUID


class StockReader(Protocol):
    """
    @brief Consulta el saldo y precio unitario por identificador.
    @details Un saldo cero identifica un producto existente.
    """

    def get_stock(self, product_id: UUID) -> int | None:
        """@brief Devuelve las unidades disponibles o None si falta el producto."""
        ...

    def get_price(self, product_id: UUID) -> Decimal | None:
        """@brief Devuelve el precio unitario del catálogo o None si falta el producto."""
        ...


# ============================================================
class StockWriter(Protocol):
    """
    @brief Operaciones de stock dentro de una transacción externa.
    @details La sesión mantiene los bloqueos hasta confirmar o revertir.
    """

    def lock_balances(self, product_ids: list[UUID]) -> dict[UUID, int]:
        """@brief Bloquea en orden de UUID y devuelve solo los saldos existentes."""
        ...

    def deduct(self, demand: dict[UUID, int]) -> None:
        """@brief Descuenta el lote validado sin confirmar la transacción."""
        ...
