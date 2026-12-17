# ============================================================
"""
@file tests/unit/orders/test_add_item_use_case.py
@author Marco Girotto, Javier Otero
@brief Pruebas unitarias del caso de uso AddItemToOrderUseCase (RF-08, RN-06).

@see app/orders/application/use_cases.py
@see specs/orders/spec.md
@see specs/integration/spec.md
"""
# ============================================================

from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.domain.exceptions import (
    AlreadyConfirmedOrderError,
    InsufficientStockError,
    InvalidQuantityError,
    ProductNotFoundError,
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
    @brief Doble en memoria de InventoryPort con precios autoritativos y disponibilidad.
    """

    def __init__(self, prices: dict[UUID, Decimal] | None = None, stock: dict[UUID, int] | None = None):
        self.prices = prices or {}
        self.stock = stock or {}
        self.default_price = Decimal("10.00")
        self.check_result = True
        self.raise_error = None
        self.checked_quantities: list[tuple[UUID, int]] = []

    def get_unit_price(self, product_id: UUID) -> Decimal:
        if self.raise_error:
            raise self.raise_error
        if self.prices and product_id not in self.prices:
            raise ProductNotFoundError(f"Product {product_id} not found")
        return self.prices.get(product_id, self.default_price)

    def check_availability(self, product_id: UUID, quantity: int) -> bool:
        self.checked_quantities.append((product_id, quantity))
        if self.raise_error:
            raise self.raise_error
        if product_id in self.stock:
            return self.stock[product_id] >= quantity
        return self.check_result

    def deduct_stock(self, items):
        if self.raise_error:
            raise self.raise_error
        return True


def test_add_item_creates_item_with_authoritative_catalog_price():
    """Agregar ítem obtiene el precio unitario desde InventoryPort y no suma impuestos."""
    from app.orders.application.use_cases import AddItemToOrderUseCase

    product_id = uuid4()
    order_id = uuid4()
    customer_id = uuid4()
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort(prices={product_id: Decimal("14.50")}, stock={product_id: 5})

    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)
    result = use_case.execute(
        order_id=order_id,
        product_id=product_id,
        quantity=2,
        user_id=customer_id,
    )

    assert len(result.order.items) == 1
    assert result.order.items[0].product_id == product_id
    assert result.order.items[0].quantity == 2
    assert result.order.items[0].unit_price == Decimal("14.50")
    assert result.order.calculate_total() == Decimal("29.00")


def test_add_item_rejects_zero_quantity():
    """Agregar ítem con cantidad 0 lanza InvalidQuantityError."""
    from app.orders.application.use_cases import AddItemToOrderUseCase

    order_id = uuid4()
    customer_id = uuid4()
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort()
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)

    with pytest.raises(InvalidQuantityError):
        use_case.execute(
            order_id=order_id,
            product_id=uuid4(),
            quantity=0,
            user_id=customer_id,
        )


def test_add_item_rejects_negative_quantity():
    """Agregar ítem con cantidad negativa lanza InvalidQuantityError."""
    from app.orders.application.use_cases import AddItemToOrderUseCase

    order_id = uuid4()
    customer_id = uuid4()
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort()
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)

    with pytest.raises(InvalidQuantityError):
        use_case.execute(
            order_id=order_id,
            product_id=uuid4(),
            quantity=-1,
            user_id=customer_id,
        )


def test_add_item_to_confirmed_order_raises_error():
    """Agregar ítem a pedido ya confirmado lanza AlreadyConfirmedOrderError."""
    from app.orders.application.use_cases import AddItemToOrderUseCase

    order_id = uuid4()
    customer_id = uuid4()
    product_id = uuid4()
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.CONFIRMED, items=[])
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort()
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)

    with pytest.raises(AlreadyConfirmedOrderError):
        use_case.execute(
            order_id=order_id,
            product_id=product_id,
            quantity=1,
            user_id=customer_id,
        )


def test_add_item_preserves_historical_price_snapshot_after_catalog_change():
    """Al incrementar un ítem existente tras cambiar el precio del catálogo, conserva el original."""
    from app.orders.application.use_cases import AddItemToOrderUseCase

    order_id = uuid4()
    customer_id = uuid4()
    product_id = uuid4()
    item = OrderItem(
        id=uuid4(),
        product_id=product_id,
        unit_price=Decimal("10.00"),
        quantity=2,
    )
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[item])
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort(prices={product_id: Decimal("99.00")}, stock={product_id: 10})
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)

    result = use_case.execute(
        order_id=order_id,
        product_id=product_id,
        quantity=3,
        user_id=customer_id,
    )

    assert result.order.items[0].quantity == 5
    assert result.order.items[0].unit_price == Decimal("10.00")
    assert result.order.calculate_total() == Decimal("50.00")


def test_add_item_validates_accumulated_quantity_against_stock():
    """Si el pedido ya contiene 2 unidades y stock es 3, intentar sumar 2 más falla (acumulado 4)."""
    from app.orders.application.use_cases import AddItemToOrderUseCase

    order_id = uuid4()
    customer_id = uuid4()
    product_id = uuid4()
    item = OrderItem(id=uuid4(), product_id=product_id, unit_price=Decimal("10.00"), quantity=2)
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[item])
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort(prices={product_id: Decimal("10.00")}, stock={product_id: 3})
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)

    with pytest.raises(InsufficientStockError):
        use_case.execute(
            order_id=order_id,
            product_id=product_id,
            quantity=2,
            user_id=customer_id,
        )

    assert inventory.checked_quantities == [(product_id, 4)]
    assert order.items[0].quantity == 2


def test_add_item_missing_product_raises_product_not_found():
    """Un producto inexistente en catálogo lanza ProductNotFoundError."""
    from app.orders.application.use_cases import AddItemToOrderUseCase

    order_id = uuid4()
    customer_id = uuid4()
    missing_id = uuid4()
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort(prices={uuid4(): Decimal("5.00")})
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)

    with pytest.raises(ProductNotFoundError):
        use_case.execute(
            order_id=order_id,
            product_id=missing_id,
            quantity=1,
            user_id=customer_id,
        )


def test_add_item_sums_all_historical_duplicate_lines_for_accumulated_stock():
    """@brief Suma todas las líneas previas del mismo producto (incluyendo duplicadas históricas)."""
    from app.orders.application.use_cases import AddItemToOrderUseCase

    order_id = uuid4()
    customer_id = uuid4()
    product_id = uuid4()
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[
            OrderItem(id=uuid4(), product_id=product_id, unit_price=Decimal("10.00"), quantity=2),
            OrderItem(id=uuid4(), product_id=product_id, unit_price=Decimal("12.00"), quantity=2),
        ],
    )
    repo = MockOrderRepo(orders_dict={order_id: order})
    inventory = MockInventoryPort(prices={product_id: Decimal("15.00")}, stock={product_id: 5})
    use_case = AddItemToOrderUseCase(order_repo=repo, inventory_port=inventory)

    with pytest.raises(InsufficientStockError):
        use_case.execute(
            order_id=order_id,
            product_id=product_id,
            quantity=2,
            user_id=customer_id,
        )

    assert inventory.checked_quantities == [(product_id, 6)]
    assert sum(item.quantity for item in order.items) == 4
