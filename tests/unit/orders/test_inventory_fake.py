# ============================================================
"""
@file tests/unit/orders/test_inventory_fake.py
@author Marco Girotto
@brief Pruebas unitarias del doble en memoria de inventario para Orders.

@see tests/unit/orders/fakes.py
@see specs/orders/spec.md
"""
# ============================================================

import pytest
from uuid import uuid4, UUID
from decimal import Decimal

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.application.use_cases import ConfirmOrderUseCase
from app.orders.application.ports.order_repository import OrderRepository
from app.orders.application.ports.inventory_port import InventoryPort
from app.orders.domain.exceptions import (
    InsufficientStockError,
    ProductNotFoundError,
    OrderNotFoundError,
    UnauthorizedOrderAccessError,
    EmptyOrderError,
    AlreadyConfirmedOrderError,
)


# ============================================================
# Dobles y pruebas de reservas todo-o-nada
# ============================================================


class MockOrderRepository:
    """
    @brief Doble en memoria de OrderRepository para pruebas con inventario simulado.
    """
    def __init__(self):
        self.orders = {}
        self.saved_orders = []

    def get_by_id(self, order_id: UUID):
        return self.orders.get(order_id)

    def save(self, order: Order) -> None:
        self.saved_orders.append(order)


class InMemoryInventoryPort(InventoryPort):
    """
    @brief Doble en memoria del puerto de inventario para verificar reservas.
    """
    
    def __init__(
        self,
        initial_stock: dict[UUID, int] = None,
        initial_prices: dict[UUID, Decimal] = None,
    ):
        self.stock = initial_stock or {}
        self.prices = initial_prices or {}
        self.reservations = {}  # product_id -> reserved quantity
        self._reserved_keys = set()  # set of (product_id, quantity) for idempotency

    def get_unit_price(self, product_id: UUID) -> Decimal:
        """Devuelve el precio unitario simulado o lanza ProductNotFoundError."""
        if product_id not in self.stock:
            raise ProductNotFoundError(f"Product {product_id} not found")
        return self.prices.get(product_id, Decimal("10.00"))
    
    def check_availability(self, product_id: UUID, quantity: int) -> bool:
        """Verifica si hay stock disponible para la cantidad solicitada."""
        if product_id not in self.stock:
            return False
        available = self.stock[product_id] - self.reservations.get(product_id, 0)
        return available >= quantity
    
    def reserve(self, product_id: UUID, quantity: int) -> None:
        """Reserva stock para un producto. Idempotente por (product_id, quantity)."""
        if product_id not in self.stock:
            raise ProductNotFoundError(f"Product {product_id} not found")
        
        available = self.stock[product_id] - self.reservations.get(product_id, 0)
        if available < quantity:
            raise InsufficientStockError(f"Insufficient stock for product {product_id}")
        
        # Idempotente: si ya se reservó esta cantidad para este producto, no suma otra vez
        key = (product_id, quantity)
        if key not in self._reserved_keys:
            self.reservations[product_id] = self.reservations.get(product_id, 0) + quantity
            self._reserved_keys.add(key)
    
    def release(self, product_id: UUID, quantity: int) -> None:
        """Libera una reserva de stock."""
        key = (product_id, quantity)
        if key in self._reserved_keys:
            self.reservations[product_id] = max(0, self.reservations[product_id] - quantity)
            if self.reservations[product_id] == 0:
                del self.reservations[product_id]
            self._reserved_keys.discard(key)
    
    def deduct_stock(self, items: list[tuple[UUID, int]]) -> None:
        """Método legacy para compatibilidad - usa reserve internamente."""
        # Primero verificar todo
        for product_id, quantity in items:
            if product_id not in self.stock:
                raise ProductNotFoundError(f"Product {product_id} not found")
            available = self.stock[product_id] - self.reservations.get(product_id, 0)
            if available < quantity:
                raise InsufficientStockError(f"Insufficient stock for product {product_id}")
        
        # Si todo OK, reservar
        for product_id, quantity in items:
            self.reserve(product_id, quantity)


def test_inventory_fake_check_availability():
    """El fake debe verificar disponibilidad correctamente."""
    product_id = uuid4()
    fake = InMemoryInventoryPort(initial_stock={product_id: 10})
    
    assert fake.check_availability(product_id, 5) is True
    assert fake.check_availability(product_id, 10) is True
    assert fake.check_availability(product_id, 11) is False
    assert fake.check_availability(uuid4(), 1) is False  # Producto inexistente


def test_inventory_fake_reserve_reduces_available():
    """Reservar debe reducir el stock disponible."""
    product_id = uuid4()
    fake = InMemoryInventoryPort(initial_stock={product_id: 10})
    
    fake.reserve(product_id, 3)
    
    assert fake.check_availability(product_id, 7) is True
    assert fake.check_availability(product_id, 8) is False


def test_inventory_fake_reserve_insufficient_stock_raises():
    """Reservar sin stock suficiente debe lanzar InsufficientStockError."""
    product_id = uuid4()
    fake = InMemoryInventoryPort(initial_stock={product_id: 5})
    
    with pytest.raises(InsufficientStockError):
        fake.reserve(product_id, 10)


def test_inventory_fake_reserve_product_not_found_raises():
    """Reservar producto inexistente debe lanzar ProductNotFoundError."""
    fake = InMemoryInventoryPort(initial_stock={})
    
    with pytest.raises(ProductNotFoundError):
        fake.reserve(uuid4(), 1)


def test_inventory_fake_release_restores_stock():
    """Liberar debe restaurar el stock disponible."""
    product_id = uuid4()
    fake = InMemoryInventoryPort(initial_stock={product_id: 10})
    
    fake.reserve(product_id, 4)
    assert fake.check_availability(product_id, 6) is True
    
    fake.release(product_id, 4)
    assert fake.check_availability(product_id, 10) is True


def test_inventory_fake_reserve_idempotent():
    """Reservar dos veces la misma cantidad debe ser idempotente."""
    product_id = uuid4()
    fake = InMemoryInventoryPort(initial_stock={product_id: 10})
    
    fake.reserve(product_id, 3)
    fake.reserve(product_id, 3)  # Segunda vez
    
    # Solo se reservó 3 una vez
    assert fake.check_availability(product_id, 7) is True


def test_confirm_order_all_or_nothing_with_compensation():
    """
    RED TEST: Flujo todo-o-nada con compensación.
    
    Escenario: 3 productos, el tercero falla por stock insuficiente.
    - Se reservan los dos primeros
    - El tercero falla
    - Se liberan los dos primeros (compensación)
    - El pedido NO se confirma (permanece en DRAFT)
    """
    order_id = uuid4()
    customer_id = uuid4()
    product_1 = uuid4()
    product_2 = uuid4()
    product_3 = uuid4()
    
    # Stock: product_1=5, product_2=5, product_3=2
    fake = InMemoryInventoryPort(initial_stock={
        product_1: 5,
        product_2: 5,
        product_3: 2,
    })
    
    # Pedido pide 3 del producto_3 (solo hay 2)
    item_1 = OrderItem(id=uuid4(), product_id=product_1, unit_price=Decimal("10.00"), tax_rate=Decimal("0.16"), quantity=1)
    item_2 = OrderItem(id=uuid4(), product_id=product_2, unit_price=Decimal("20.00"), tax_rate=Decimal("0.16"), quantity=2)
    item_3 = OrderItem(id=uuid4(), product_id=product_3, unit_price=Decimal("30.00"), tax_rate=Decimal("0.16"), quantity=3)  # FALLA
    
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[item_1, item_2, item_3],
    )
    
    repo = MockOrderRepository()
    repo.orders[order_id] = order
    
    # El caso de uso debe usar el nuevo puerto con check/reserve/release
    use_case = ConfirmOrderUseCase(order_repo=repo, inventory_port=fake)
    
    # Debe fallar por stock insuficiente en product_3
    with pytest.raises(InsufficientStockError):
        use_case.execute(order_id=order_id, user_id=customer_id)
    
    # VERIFICACIONES DE COMPENSACIÓN TODO-O-NADA:
    # 1. El pedido permanece en DRAFT
    assert order.status == OrderStatus.DRAFT
    
    # 2. NO se guardó en el repositorio
    assert len(repo.saved_orders) == 0
    
    # 3. El stock de product_1 y product_2 fue liberado (compensación)
    # stock inicial: 5, 5, 2
    # Se intentó reservar: 1, 2, 3
    # Al fallar el tercero, se liberan los dos primeros
    assert fake.check_availability(product_1, 5) is True  # Stock completo restaurado
    assert fake.check_availability(product_2, 5) is True  # Stock completo restaurado
    assert fake.check_availability(product_3, 2) is True  # Stock intacto (no se llegó a reservar)