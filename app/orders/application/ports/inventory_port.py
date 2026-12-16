from abc import ABC, abstractmethod
from typing import List, Tuple
from uuid import UUID


class InventoryPort(ABC):
    """Puerto para operaciones de inventario/stock."""

    @abstractmethod
    def check_availability(self, product_id: UUID, quantity: int) -> bool:
        """
        Verifica si hay stock disponible para la cantidad solicitada.
        Retorna False si el producto no existe o no hay stock suficiente.
        """
        ...

    @abstractmethod
    def reserve(self, product_id: UUID, quantity: int) -> None:
        """
        Reserva stock para un producto.
        Lanza InsufficientStockError si no hay stock suficiente.
        Lanza ProductNotFoundError si el producto no existe.
        Debe ser idempotente por (product_id, quantity) dentro de la misma operación.
        """
        ...

    @abstractmethod
    def release(self, product_id: UUID, quantity: int) -> None:
        """
        Libera una reserva de stock previamente hecha.
        """
        ...

    @abstractmethod
    def deduct_stock(self, items: List[Tuple[UUID, int]]) -> None:
        """
        Método legacy: solicita el descuento de stock de los productos indicados.
        Operación atómica todo-o-nada.
        Lanza InsufficientStockError o ProductNotFoundError si falla.
        """
        ...