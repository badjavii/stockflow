"""Fake en memoria del puerto de inventario para pruebas."""
from typing import List, Tuple
from uuid import UUID

from app.orders.application.ports.inventory_port import InventoryPort
from app.orders.domain.exceptions import InsufficientStockError, ProductNotFoundError


class InMemoryStockInventoryPort(InventoryPort):
    """
    Fake en memoria del puerto de inventario.
    
    Uso: para pruebas unitarias y entornos de desarrollo.
    No para producción, que debe usar un adaptador conectado al módulo de inventario real.
    """

    def __init__(self, initial_stock: dict[UUID, int] | None = None):
        """
        Inicializa el fake con stock por producto.
        
        Args:
            initial_stock: Diccionario {product_id: quantity}. Si no se proporciona, el stock es vacío.
        """
        self._stock: dict[UUID, int] = initial_stock or {}
        self._reservations: dict[UUID, int] = {}  # product_id -> reserved quantity
        self._reserved_keys: set[Tuple[UUID, int]] = set()  # idempotency tracking

    def check_availability(self, product_id: UUID, quantity: int) -> bool:
        """Verifica si hay stock disponible para la cantidad solicitada."""
        if product_id not in self._stock:
            return False
        available = self._stock[product_id] - self._reservations.get(product_id, 0)
        return available >= quantity

    def reserve(self, product_id: UUID, quantity: int) -> None:
        """
        Reserva stock para un producto.
        
        Lanza:
            - ProductNotFoundError: si el producto no existe
            - InsufficientStockError: si no hay stock suficiente disponible
        """
        if product_id not in self._stock:
            raise ProductNotFoundError(f"Product {product_id} not found")

        available = self._stock[product_id] - self._reservations.get(product_id, 0)
        if available < quantity:
            raise InsufficientStockError(f"Insufficient stock for product {product_id}")

        # Idempotente: evitar doble conteo de la misma reserva
        key = (product_id, quantity)
        if key not in self._reserved_keys:
            self._reservations[product_id] = self._reservations.get(product_id, 0) + quantity
            self._reserved_keys.add(key)

    def release(self, product_id: UUID, quantity: int) -> None:
        """Libera una reserva de stock previamente hecha."""
        key = (product_id, quantity)
        if key in self._reserved_keys:
            self._reservations[product_id] = max(0, self._reservations[product_id] - quantity)
            if self._reservations[product_id] == 0:
                del self._reservations[product_id]
            self._reserved_keys.discard(key)

    def deduct_stock(self, items: List[Tuple[UUID, int]]) -> None:
        """
        Descuenta stock de forma atómica (todo-o-nada).
        
        Primero verifica todo, luego reserva todo si todo está OK.
        Lanza ProductNotFoundError o InsufficientStockError si falla.
        """
        # Fase 1: Verificar disponibilidad de todos
        for product_id, quantity in items:
            if product_id not in self._stock:
                raise ProductNotFoundError(f"Product {product_id} not found")
            available = self._stock[product_id] - self._reservations.get(product_id, 0)
            if available < quantity:
                raise InsufficientStockError(f"Insufficient stock for product {product_id}")

        # Fase 2: Reservar todo si verificación exitosa
        for product_id, quantity in items:
            self.reserve(product_id, quantity)