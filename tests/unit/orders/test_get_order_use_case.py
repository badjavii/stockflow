"""Tests para GetOrderUseCase - Consultar pedido propio."""
import pytest
from uuid import uuid4, UUID
from decimal import Decimal

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.domain.exceptions import OrderNotFoundError, UnauthorizedOrderAccessError


class MockOrderRepo:
    """Mock repository para pruebas."""
    def __init__(self, orders_dict=None):
        self._orders = orders_dict or {}

    def get_by_id(self, order_id: UUID):
        return self._orders.get(order_id)


def test_get_order_returns_order():
    """Consultar pedido existente retorna el pedido."""
    from app.orders.application.use_cases import GetOrderUseCase

    order_id = uuid4()
    customer_id = uuid4()

    item = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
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
    use_case = GetOrderUseCase(order_repo=repo)

    result = use_case.execute(order_id=order_id, user_id=customer_id)

    assert result.order.id == order_id
    assert result.order.customer_id == customer_id
    assert len(result.order.items) == 1


def test_get_order_not_found_raises_error():
    """Consultar pedido inexistente lanza OrderNotFoundError."""
    from app.orders.application.use_cases import GetOrderUseCase

    order_id = uuid4()
    customer_id = uuid4()

    repo = MockOrderRepo(orders_dict={})
    use_case = GetOrderUseCase(order_repo=repo)

    with pytest.raises(OrderNotFoundError):
        use_case.execute(order_id=order_id, user_id=customer_id)


def test_get_order_unauthorized_raises_error():
    """Consultar pedido de otro usuario lanza UnauthorizedOrderAccessError."""
    from app.orders.application.use_cases import GetOrderUseCase

    order_id = uuid4()
    customer_id = uuid4()
    other_user_id = uuid4()

    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )

    repo = MockOrderRepo(orders_dict={order_id: order})
    use_case = GetOrderUseCase(order_repo=repo)

    with pytest.raises(UnauthorizedOrderAccessError):
        use_case.execute(order_id=order_id, user_id=other_user_id)