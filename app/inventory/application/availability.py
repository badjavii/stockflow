# ============================================================
"""
@file app/inventory/application/availability.py
@author Gustavo Morales
@brief Consulta de disponibilidad.
@details Delega la suficiencia al dominio sin descontar unidades.
@see specs/inventory/RF-05/task.md
"""
# ============================================================

from uuid import UUID

from app.inventory.application.ports.stock import StockReader
from app.inventory.domain.stock import has_available_stock


class AvailabilityService:
    """
    @brief Evalúa la disponibilidad de un producto.
    @details Conserva los errores técnicos del puerto.
    """

    def __init__(self, reader: StockReader) -> None:
        self.reader = reader

    def check_availability(self, product_id: UUID, quantity: int) -> bool:
        """
        @brief Consulta el saldo para un incremento solicitado.
        @details La ausencia equivale a falta de disponibilidad.
        @param product_id Identificador del producto.
        @param quantity Unidades solicitadas.
        @return Verdadero si el producto existe y cubre la demanda.
        """
        stock = self.reader.get_stock(product_id)
        return stock is not None and has_available_stock(stock, quantity)
