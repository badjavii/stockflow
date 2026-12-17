# ============================================================
"""
@file app/inventory/application/availability.py
@author Gustavo Morales, Javier Otero
@brief Consulta de disponibilidad y precio unitario autoritativo.
@details Delega la suficiencia al dominio sin descontar unidades.
@see specs/inventory/RF-05/task.md
@see specs/integration/spec.md
"""
# ============================================================

from decimal import Decimal
from uuid import UUID

from app.inventory.application.ports.stock import StockReader
from app.inventory.domain.exceptions import ProductNotFoundError
from app.inventory.domain.stock import has_available_stock


class AvailabilityService:
    """
    @brief Evalúa la disponibilidad y recupera precios autoritativos de un producto.
    @details Conserva los errores técnicos del puerto.
    """

    def __init__(self, reader: StockReader) -> None:
        self.reader = reader

    def check_availability(self, product_id: UUID, quantity: int) -> bool:
        """
        @brief Consulta el saldo para la demanda acumulada solicitada.
        @details La ausencia equivale a falta de disponibilidad.
        @param product_id Identificador del producto.
        @param quantity Unidades solicitadas.
        @return Verdadero si el producto existe y cubre la demanda.
        """
        stock = self.reader.get_stock(product_id)
        return stock is not None and has_available_stock(stock, quantity)

    def get_unit_price(self, product_id: UUID) -> Decimal:
        """
        @brief Recupera el precio unitario vigente del catálogo.
        @param product_id Identificador del producto.
        @return Precio unitario decimal del producto.
        @exception ProductNotFoundError Si el producto no existe en catálogo.
        """
        price = self.reader.get_price(product_id)
        if price is None:
            raise ProductNotFoundError(product_id)
        return price
