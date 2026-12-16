"""Tests para ListOrdersUseCase - Listar pedidos propios."""
import pytest
from uuid import uuid4, UUID
from decimal import Decimal

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.domain.exceptions import UnauthorizedOrderAccessError


class MockOrderRepo:
    """Mock repository para pruebas."""
    def __init__(self, orders_dict=None):
        self._orders = orders_dict or {}

    def get_by_id(self, order_id: UUID):
        return self._orders.get(order_id)

    def list_by_customer(self, customer_id: UUID):
        return [o for o in self._orders.values() if o.customer_id == customer_id]


def test_list_orders_returns_only_own_orders():
    """Listar pedidos retorna solo los del usuario autenticado."""
    from app.orders.application.use_cases import ListOrdersUseCase

    customer_id = uuid4()
    other_customer_id = uuid4()

    # Pedidos del cliente
    order1 = Order(
        id=uuid4(),
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )
    order2 = Order(
        id=uuid4(),
        customer_id=customer_id,
        status=OrderStatus.CONFIRMED,
        items=[],
    )
    # Pedido de otro cliente
    order3 = Order(
        id=uuid4(),
        customer_id=other_customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )

    repo = MockOrderRepo(orders_dict={
        order1.id: order1,
        order2.id: order2,
        order3.id: order3,
    })
    use_case = ListOrdersUseCase(order_repo=repo)

    result = use_case.execute(user_id=customer_id)

    assert len(result.orders) == 2
    assert all(o.customer_id == customer_id for o in result.orders)


def test_list_orders_empty_when_no_orders():
    """Listar pedidos retorna lista vacía si no hay pedidos."""
    from app.orders.application.use_cases import ListOrdersUseCase

    customer_id = uuid4()

    repo = MockOrderRepo(orders_dict={})
    use_case = ListOrdersUseCase(order_repo=repo)

    result = use_case.execute(user_id=customer_id)

    assert result.orders == []


def test_list_orders_preserves_order_statuses():
    """Listar pedidos mantiene los estados de los pedidos."""
    from app.orders.application.use_cases import ListOrdersUseCase

    customer_id = uuid4()

    order_draft = Order(
        id=uuid4(),
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )
    order_confirmed = Order(
        id=uuid4(),
        customer_id=customer_id,
        status=OrderStatus.CONFIRMED,
        items=[],
    )

    repo = MockOrderRepo(orders_dict={
        order_draft.id: order_draft,
        order_confirmed.id: order_confirmed,
    })
    use_case = ListOrdersUseCase(order_repo=repo)

    result = use_case.execute(user_id=customer_id)

    statuses = {o.status for o in result.orders}
    assert OrderStatus.DRAFT in statuses
    assert OrderStatus.CONFIRMED in statuses