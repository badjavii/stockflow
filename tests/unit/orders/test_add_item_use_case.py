# ============================================================
"""
@file tests/unit/orders/test_add_item_use_case.py
@author Marco Girotto
@brief Pruebas unitarias del caso de uso AddItemToOrderUseCase (RF-08).

@see app/orders/application/use_cases.py
@see specs/orders/spec.md
"""
# ============================================================

import pytest
from uuid import uuid4, UUID
from decimal import Decimal

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.domain.exceptions import (
    EmptyOrderError,
    AlreadyConfirmedOrderError,
    InvalidQuantityError,
    InsufficientStockError,
)


# ============================================================
# Dobles en memoria y pruebas de incorporación de ítems
# ============================================================


class MockOrderRepo:
    """
    @brief Doble en memoria de OrderRepository para pruebas de adición de ítems.
    """
    def __init__(self, orders_dict=None):
        self._orders = orders_dict or {}
        self.saved_orders = []

    def get_by_id(self, order_id: UUID):
        return self._orders.get(order_id)

    def save(self, order: Order) -> None:
        self.saved_orders.append(order)
        self._orders[order.id] = order


class MockInventoryPort:
    """
    @brief Doble en memoria de InventoryPort para verificación de disponibilidad.
    """
    def __init__(self):
        self.check_result = True
        self.raise_error = None

    def check_availability(self, product_id: UUID, quantity: int) -> bool:
        if self.raise_error:
            raise self.raise_error
        return self.check_result

    def deduct_stock(self, items):
        if self.raise_error:
            raise self.raise_error
        return True


def test_add_item_creates_item_with_valid_quantity():
    """Agregar ítem con cantidad válida crea el item."""
    from app.orders.application.use_cases import AddItemToOrderUseCase
    
    product_id = uuid4()
    order_id = uuid4()
    customer_id = uuid4()
    
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )
    
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort()
    
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)
    result = use_case.execute(
        order_id=order_id,
        product_id=product_id,
        quantity=2,
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        user_id=customer_id
    )
    
    assert len(result.order.items) == 1
    assert result.order.items[0].product_id == product_id
    assert result.order.items[0].quantity == 2
    assert result.order.items[0].unit_price == Decimal("10.00")
    assert result.order.items[0].tax_rate == Decimal("0.16")


def test_add_item_rejects_zero_quantity():
    """Agregar ítem con cantidad 0 lanza InvalidQuantityError."""
    from app.orders.application.use_cases import AddItemToOrderUseCase
    
    item_id = uuid4()
    order_id = uuid4()
    customer_id = uuid4()
    
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )
    
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort()
    
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)
    
    with pytest.raises(InvalidQuantityError):
        use_case.execute(
            order_id=order_id,
            product_id=uuid4(),
            quantity=0,
            unit_price=Decimal("10.00"),
            tax_rate=Decimal("0.16"),
            user_id=customer_id
        )


def test_add_item_rejects_negative_quantity():
    """Agregar ítem con cantidad negativa lanza InvalidQuantityError."""
    from app.orders.application.use_cases import AddItemToOrderUseCase
    
    order_id = uuid4()
    customer_id = uuid4()
    
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )
    
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort()
    
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)
    
    with pytest.raises(InvalidQuantityError):
        use_case.execute(
            order_id=order_id,
            product_id=uuid4(),
            quantity=-1,
            unit_price=Decimal("10.00"),
            tax_rate=Decimal("0.16"),
            user_id=customer_id
        )


def test_add_item_to_confirmed_order_raises_error():
    """Agregar ítem a pedido ya confirmado lanza AlreadyConfirmedOrderError."""
    from app.orders.application.use_cases import AddItemToOrderUseCase
    
    order_id = uuid4()
    customer_id = uuid4()
    product_id = uuid4()
    
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.CONFIRMED,  # Ya confirmado
        items=[],
    )
    
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort()
    
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)
    
    with pytest.raises(AlreadyConfirmedOrderError):
        use_case.execute(
            order_id=order_id,
            product_id=product_id,
            quantity=1,
            unit_price=Decimal("10.00"),
            tax_rate=Decimal("0.16"),
            user_id=customer_id
        )


def test_add_item_price_snapshot_not_recalculated():
    """Verifica que snapshot de precio/tax_rate se mantiene al agregar."""
    from app.orders.application.use_cases import AddItemToOrderUseCase
    
    order_id = uuid4()
    customer_id = uuid4()
    product_id = uuid4()
    
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )
    
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort()
    
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)
    
    # Agregar con un precio y tasa
    result = use_case.execute(
        order_id=order_id,
        product_id=product_id,
        quantity=2,
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        user_id=customer_id
    )
    
    # Verificar que los snapshots se preservaron
    assert result.order.items[0].unit_price == Decimal("10.00")
    assert result.order.items[0].tax_rate == Decimal("0.16")
    
    # El total del ítem debe ser calculado en el momento
    expected_subtotal = Decimal("20.00")
    expected_tax = Decimal("3.20")
    expected_total = Decimal("23.20")
    
    assert result.order.items[0].calculate_subtotal() == expected_subtotal
    assert result.order.items[0].calculate_tax() == expected_tax
    assert result.order.items[0].calculate_total() == expected_total


def test_add_item_increments_existing_item():
    """Agregar más del mismo producto incrementa la cantidad existente."""
    from app.orders.application.use_cases import AddItemToOrderUseCase
    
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
    
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort()
    
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)
    
    # Agregar más unidades (pero mantiene el snapshot original)
    result = use_case.execute(
        order_id=order_id,
        product_id=product_id,
        quantity=3,
        unit_price=Decimal("12.00"),  # Precio diferente, pero se ignora
        tax_rate=Decimal("0.18"),  # Tasa diferente, pero se ignora
        user_id=customer_id
    )
    
    # La cantidad debió incrementarse
    assert result.order.items[0].quantity == 5
    # El snapshot original se mantiene
    assert result.order.items[0].unit_price == Decimal("10.00")
    assert result.order.items[0].tax_rate == Decimal("0.16")