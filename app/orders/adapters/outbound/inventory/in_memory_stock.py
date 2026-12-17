# ============================================================
"""
@file app/orders/adapters/outbound/inventory/in_memory_stock.py
@author Marco Girotto
@brief Doble en memoria del puerto InventoryPort para pruebas de Orders.

@details Emula verificación de disponibilidad, reservas idempotentes por
         (product_id, quantity), liberación y descuento atómico todo-o-nada
         sin dependencias externas ni acceso a PostgreSQL.

@warning Adaptador provisional destinado únicamente a pruebas y desarrollo
         aislado; la ejecución productiva debe utilizar InventoryAdapter.

@see app/orders/application/ports/inventory_port.py
@see app/orders/adapters/outbound/inventory/adapter.py
"""
# ============================================================

from typing import List, Tuple
from uuid import UUID

from app.orders.application.ports.inventory_port import InventoryPort
from app.orders.domain.exceptions import InsufficientStockError, ProductNotFoundError


class InMemoryStockInventoryPort(InventoryPort):
    """
    @brief Implementación sintética en memoria de InventoryPort.
    """

    def __init__(self, initial_stock: dict[UUID, int] | None = None):
        """
        @brief Inicializa el inventario simulado con saldos por producto.

        @param initial_stock Mapa opcional {product_id: quantity}; vacío por defecto.
        """
        self._stock: dict[UUID, int] = initial_stock or {}
        self._reservations: dict[UUID, int] = {}
        self._reserved_keys: set[Tuple[UUID, int]] = set()

    def check_availability(self, product_id: UUID, quantity: int) -> bool:
        """
        @brief Verifica si existe saldo no reservado suficiente para la cantidad dada.

        @param product_id Identificador UUID del producto.
        @param quantity Unidades solicitadas.
        @return True si el producto existe y su saldo disponible cubre quantity.
        """
        if product_id not in self._stock:
            return False
        available = self._stock[product_id] - self._reservations.get(product_id, 0)
        return available >= quantity

    def reserve(self, product_id: UUID, quantity: int) -> None:
        """
        @brief Registra una reserva transitoria idempotente por (product_id, quantity).

        @param product_id Identificador UUID del producto.
        @param quantity Unidades a reservar.

        @exception ProductNotFoundError Si el producto no existe en el mapa inicial.
        @exception InsufficientStockError Si el saldo disponible es insuficiente.
        """
        if product_id not in self._stock:
            raise ProductNotFoundError(f"Product {product_id} not found")

        available = self._stock[product_id] - self._reservations.get(product_id, 0)
        if available < quantity:
            raise InsufficientStockError(f"Insufficient stock for product {product_id}")

        key = (product_id, quantity)
        if key not in self._reserved_keys:
            self._reservations[product_id] = self._reservations.get(product_id, 0) + quantity
            self._reserved_keys.add(key)

    def release(self, product_id: UUID, quantity: int) -> None:
        """
        @brief Libera una reserva previamente registrada por (product_id, quantity).

        @param product_id Identificador UUID del producto.
        @param quantity Unidades de la reserva a descartar.
        """
        key = (product_id, quantity)
        if key in self._reserved_keys:
            self._reservations[product_id] = max(0, self._reservations[product_id] - quantity)
            if self._reservations[product_id] == 0:
                del self._reservations[product_id]
            self._reserved_keys.discard(key)

    def deduct_stock(self, items: List[Tuple[UUID, int]]) -> None:
        """
        @brief Descuenta todas las líneas de forma atómica todo-o-nada en memoria.

        @param items Lista de pares (product_id, quantity) a verificar y reservar.

        @exception ProductNotFoundError Si algún producto no existe.
        @exception InsufficientStockError Si falta saldo disponible para alguna línea.
        """
        # --------------------------------------------------------
        # Fase 1: Verificación previa de disponibilidad de todo el lote
        # --------------------------------------------------------
        for product_id, quantity in items:
            if product_id not in self._stock:
                raise ProductNotFoundError(f"Product {product_id} not found")
            available = self._stock[product_id] - self._reservations.get(product_id, 0)
            if available < quantity:
                raise InsufficientStockError(f"Insufficient stock for product {product_id}")

        # --------------------------------------------------------
        # Fase 2: Registro conjunto tras superar toda validación
        # --------------------------------------------------------
        for product_id, quantity in items:
            self.reserve(product_id, quantity)
