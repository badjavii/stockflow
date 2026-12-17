# ============================================================
"""
@file app/inventory/application/ports/stock.py
@author Gustavo Morales
@brief Puerto de lectura de existencias.
@details Permite consultar saldos sin cargar el catálogo.
@see specs/inventory/RF-05/task.md
"""
# ============================================================

from typing import Protocol
from uuid import UUID


class StockReader(Protocol):
    """
    @brief Consulta el saldo por identificador.
    @details Un saldo cero identifica un producto existente.
    """

    def get_stock(self, product_id: UUID) -> int | None:
        """@brief Devuelve las unidades disponibles o None si falta el producto."""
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
