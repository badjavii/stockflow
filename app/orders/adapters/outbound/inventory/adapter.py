# ============================================================
"""
@file app/orders/adapters/outbound/inventory/adapter.py
@author Gustavo Morales
@brief Adapta el inventario al puerto de pedidos.
@details Una instancia por operación, sin gestionar commits.
@see specs/inventory/RF-05/task.md
"""
# ============================================================

from contextlib import contextmanager
from decimal import Decimal
from uuid import UUID

from app.inventory.application.availability import AvailabilityService
from app.inventory.application.stock import StockOperation
from app.inventory.domain import exceptions as inventory
from app.orders.application.ports.inventory_port import InventoryPort
from app.orders.domain import exceptions as orders


@contextmanager
def _translate_errors():
    """@brief Convierte únicamente los rechazos de dominio al contrato de Orders."""
    try:
        yield
    except inventory.ProductNotFoundError as error:
        raise orders.ProductNotFoundError(*error.args) from error
    except inventory.InsufficientStockError as error:
        raise orders.InsufficientStockError(*error.args) from error
    except inventory.InvalidQuantityError as error:
        raise orders.InvalidQuantityError(*error.args) from error


# ============================================================
class InventoryAdapter(InventoryPort):
    """
    @brief Conecta los casos de uso de Orders con Inventory.
    @details La lectura y la operación comparten el mismo contexto transaccional.
    """

    def __init__(self, availability: AvailabilityService, operation: StockOperation):
        self.availability = availability
        self.operation = operation

    def get_unit_price(self, product_id: UUID) -> Decimal:
        """@brief Obtiene el precio unitario autoritativo traduciendo ProductNotFoundError."""
        with _translate_errors():
            return self.availability.get_unit_price(product_id)

    def check_availability(self, product_id: UUID, quantity: int) -> bool:
        """@brief Consulta el incremento sin reservarlo."""
        return self.availability.check_availability(product_id, quantity)

    def reserve(self, product_id: UUID, quantity: int) -> None:
        """@brief Reserva las unidades durante esta operación."""
        with _translate_errors():
            self.operation.reserve(product_id, quantity)

    def release(self, product_id: UUID, quantity: int) -> None:
        """@brief Descarta la reserva transitoria."""
        self.operation.release(product_id, quantity)

    def deduct_stock(self, items: list[tuple[UUID, int]]) -> None:
        """@brief Procesa el conjunto en una sola operación."""
        with _translate_errors():
            self.operation.deduct_stock(items)
