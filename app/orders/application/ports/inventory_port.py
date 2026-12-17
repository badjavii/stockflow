# ============================================================
"""
@file app/orders/application/ports/inventory_port.py
@author Marco Girotto
@brief Puerto de aplicación para consultar disponibilidad y descontar stock.

@details Desacopla los casos de uso de Orders respecto a la implementación
         concreta del catálogo e inventario (RNF-06, RN-03, RN-04).

@see specs/orders/spec.md
@see app/orders/adapters/outbound/inventory/adapter.py
"""
# ============================================================

from abc import ABC, abstractmethod
from decimal import Decimal
from typing import List, Tuple
from uuid import UUID


class InventoryPort(ABC):
    """
    @brief Contrato abstracto de interacción de Orders hacia Inventory.
    """

    @abstractmethod
    def get_unit_price(self, product_id: UUID) -> Decimal:
        """
        @brief Obtiene el precio unitario autoritativo del producto desde el catálogo.

        @param product_id Identificador UUID del producto.
        @return Precio unitario vigente en catálogo.
        @exception ProductNotFoundError Si el producto no existe en catálogo.
        """
        ...

    @abstractmethod
    def check_availability(self, product_id: UUID, quantity: int) -> bool:
        """
        @brief Verifica si existe stock disponible suficiente para la cantidad solicitada.

        @param product_id Identificador UUID del producto a consultar.
        @param quantity Cantidad positiva requerida.
        @return True si el producto existe y cubre quantity; False en caso contrario.
        """
        ...

    @abstractmethod
    def reserve(self, product_id: UUID, quantity: int) -> None:
        """
        @brief Registra una reserva transitoria dentro de la operación en curso.

        @details Debe ser idempotente por el par (product_id, quantity) en la
                 misma operación para evitar doble reserva.

        @param product_id Identificador UUID del producto.
        @param quantity Cantidad positiva a reservar.

        @exception InsufficientStockError Si no hay stock suficiente disponible (RN-03).
        @exception ProductNotFoundError Si el producto no existe en catálogo.
        """
        ...

    @abstractmethod
    def release(self, product_id: UUID, quantity: int) -> None:
        """
        @brief Libera una reserva transitoria previamente efectuada en la operación.

        @param product_id Identificador UUID del producto.
        @param quantity Cantidad de la reserva a liberar.
        """
        ...

    @abstractmethod
    def deduct_stock(self, items: List[Tuple[UUID, int]]) -> None:
        """
        @brief Solicita el descuento atómico de stock para todas las líneas del pedido (RN-04).

        @details Operación todo-o-nada dentro del límite transaccional correspondiente (RNF-03).

        @param items Pares (product_id, quantity) a descontar en inventario.

        @exception InsufficientStockError Si falta stock en alguno de los productos (RN-03).
        @exception ProductNotFoundError Si algún producto no existe en catálogo.
        """
        ...
