# ============================================================
"""
@file app/inventory/application/stock.py
@author Gustavo Morales
@brief Reservas transitorias de una confirmación.
@details El consumidor controla la transacción y revierte ante excepciones.
@see specs/inventory/RF-06/task.md
"""
# ============================================================

from collections.abc import Iterable
from uuid import UUID

from app.inventory.application.ports.stock import StockWriter
from app.inventory.domain.stock import consolidate_demand, validate_demand


class StockOperation:
    """
    @brief Coordina un único descuento conjunto.
    @details Cada instancia conserva reservas locales por producto y cantidad.
    """

    def __init__(self, store: StockWriter) -> None:
        self.store = store
        self._reservations: set[tuple[UUID, int]] = set()
        self._closed = False

    def __enter__(self) -> "StockOperation":
        self._ensure_open()
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self._close()

    def _close(self) -> None:
        self._reservations.clear()
        self._closed = True

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("Stock operation already closed")

    def reserve(self, product_id: UUID, quantity: int) -> None:
        """
        @brief Reserva un par una sola vez por operación.
        @details Comprueba la suma con las reservas previas del producto.
        @param product_id Producto solicitado.
        @param quantity Cantidad positiva.
        """
        self._ensure_open()
        pair = (product_id, quantity)
        consolidate_demand([pair])
        if pair in self._reservations:
            return
        total = quantity + sum(q for p, q in self._reservations if p == product_id)
        validate_demand({product_id: total}, self.store.lock_balances([product_id]))
        self._reservations.add(pair)

    def release(self, product_id: UUID, quantity: int) -> None:
        """
        @brief Descarta la reserva local si existe.
        @details No altera el saldo persistido.
        @param product_id Identificador del producto.
        @param quantity Unidades de la reserva.
        """
        self._ensure_open()
        self._reservations.discard((product_id, quantity))

    def deduct_stock(self, items: Iterable[tuple[UUID, int]]) -> None:
        """
        @brief Valida el lote completo y consume sus reservas una sola vez.
        @details Las reservas coincidentes no se vuelven a sumar.
        @param items Líneas del pedido previamente validado por Orders.
        @exception RuntimeError La operación ya terminó.
        """
        self._ensure_open()
        try:
            demand = consolidate_demand(items)
            balances = self.store.lock_balances(sorted(demand))
            # El lote definitivo incluye las reservas de esta misma operación.
            validate_demand(demand, balances)
            self.store.deduct(demand)
        finally:
            self._close()
