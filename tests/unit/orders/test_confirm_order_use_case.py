# ============================================================
"""
@file tests/unit/orders/test_confirm_order_use_case.py
@author Marco Girotto
@brief Pruebas unitarias del caso de uso ConfirmOrderUseCase (RF-10, RNF-03).

@see app/orders/application/use_cases.py
@see specs/orders/spec.md
"""
# ============================================================

from decimal import Decimal
from uuid import uuid4
import pytest
from unittest.mock import Mock, MagicMock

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
# Dobles en memoria y pruebas de confirmación de pedidos
# ============================================================


class MockOrderRepository:
    """
    @brief Doble en memoria de OrderRepository para pruebas de confirmación.
    """

    def __init__(self):
        self.orders = {}
        self.saved_orders = []

    def get_by_id(self, order_id: uuid4) -> Order | None:
        return self.orders.get(order_id)

    def save(self, order: Order) -> None:
        self.saved_orders.append(order)


class MockInventoryPort:
    """
    @brief Doble en memoria de InventoryPort para simular éxito o error de descuento.
    """
    def __init__(self):
        self.deducted_items = []
        self.raise_error = None

    def deduct_stock(self, items: list[tuple[uuid4, int]]) -> None:
        self.deducted_items = items
        if self.raise_error:
            raise self.raise_error


def test_confirm_order_insufficient_stock_aborts_and_keeps_draft() -> None:
    order_id = uuid4()
    customer_id = uuid4()
    product_id = uuid4()

    item = OrderItem(
        id=uuid4(),
        product_id=product_id,
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=5,
    )

    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[item],
    )

    repo = MockOrderRepository()
    repo.orders[order_id] = order

    inventory = MockInventoryPort()
    inventory.raise_error = InsufficientStockError("Insufficient stock for product")

    use_case = ConfirmOrderUseCase(order_repo=repo, inventory_port=inventory)

    with pytest.raises(InsufficientStockError):
        use_case.execute(order_id=order_id, user_id=customer_id)

    # Verificar que el pedido sigue en DRAFT
    assert order.status == OrderStatus.DRAFT
    # Verificar que NO se guardó el pedido
    assert len(repo.saved_orders) == 0
    # Verificar que se intentó deducir stock
    assert inventory.deducted_items == [(product_id, 5)]


def test_confirm_order_product_not_found_aborts() -> None:
    order_id = uuid4()
    customer_id = uuid4()
    product_id = uuid4()

    item = OrderItem(
        id=uuid4(),
        product_id=product_id,
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=1,
    )

    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[item],
    )

    repo = MockOrderRepository()
    repo.orders[order_id] = order

    inventory = MockInventoryPort()
    inventory.raise_error = ProductNotFoundError("Product not found")

    use_case = ConfirmOrderUseCase(order_repo=repo, inventory_port=inventory)

    with pytest.raises(ProductNotFoundError):
        use_case.execute(order_id=order_id, user_id=customer_id)

    assert order.status == OrderStatus.DRAFT
    assert len(repo.saved_orders) == 0
    assert inventory.deducted_items == [(product_id, 1)]


def test_confirm_order_success_deducts_stock_and_saves() -> None:
    order_id = uuid4()
    customer_id = uuid4()
    product_id = uuid4()

    item = OrderItem(
        id=uuid4(),
        product_id=product_id,
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=2,
    )

    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[item],
    )

    repo = MockOrderRepository()
    repo.orders[order_id] = order

    inventory = MockInventoryPort()

    use_case = ConfirmOrderUseCase(order_repo=repo, inventory_port=inventory)

    result = use_case.execute(order_id=order_id, user_id=customer_id)

    # Verificar que el pedido se confirmó
    assert order.status == OrderStatus.CONFIRMED
    # Verificar que se guardó el pedido
    assert len(repo.saved_orders) == 1
    assert repo.saved_orders[0] is order
    # Verificar que se dedujo stock con los parámetros correctos
    assert inventory.deducted_items == [(product_id, 2)]
    # Verificar el resultado del caso de uso
    assert result.order is order
    assert result.order.status == OrderStatus.CONFIRMED


def test_confirm_order_unauthorized_user() -> None:
    order_id = uuid4()
    customer_id = uuid4()
    other_user_id = uuid4()
    product_id = uuid4()

    item = OrderItem(
        id=uuid4(),
        product_id=product_id,
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=1,
    )

    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[item],
    )

    repo = MockOrderRepository()
    repo.orders[order_id] = order

    inventory = MockInventoryPort()

    use_case = ConfirmOrderUseCase(order_repo=repo, inventory_port=inventory)

    with pytest.raises(UnauthorizedOrderAccessError):
        use_case.execute(order_id=order_id, user_id=other_user_id)

    assert order.status == OrderStatus.DRAFT
    assert len(repo.saved_orders) == 0
    assert len(inventory.deducted_items) == 0