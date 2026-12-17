# ============================================================
"""
@file tests/unit/orders/test_get_order_use_case.py
@author Marco Girotto
@brief Pruebas unitarias del caso de uso GetOrderUseCase (RF-09, RN-07).

@see app/orders/application/use_cases.py
@see specs/orders/spec.md
"""
# ============================================================

from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.domain.exceptions import OrderNotFoundError, UnauthorizedOrderAccessError


# ============================================================
# Doble en memoria y pruebas de consulta individual
# ============================================================


class MockOrderRepo:
    """
    @brief Doble en memoria de OrderRepository para consulta por identificador.
    """

    def __init__(self, orders_dict=None):
        self._orders = orders_dict or {}

    def get_by_id(self, order_id: UUID):
        return self._orders.get(order_id)


def test_get_order_returns_order():
    """@brief Consultar pedido existente del propietario devuelve la entidad esperada."""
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
    """@brief Consultar pedido inexistente lanza OrderNotFoundError."""
    from app.orders.application.use_cases import GetOrderUseCase

    order_id = uuid4()
    customer_id = uuid4()

    repo = MockOrderRepo(orders_dict={})
    use_case = GetOrderUseCase(order_repo=repo)

    with pytest.raises(OrderNotFoundError):
        use_case.execute(order_id=order_id, user_id=customer_id)


def test_get_order_unauthorized_raises_error():
    """@brief Consultar pedido ajeno lanza UnauthorizedOrderAccessError (RN-07)."""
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


def test_get_order_allows_admin_for_any_customer_order():
    """@brief ADMIN puede consultar cualquier pedido del sistema sin ser propietario (RF-09)."""
    from app.orders.application.use_cases import GetOrderUseCase

    order_id = uuid4()
    customer_id = uuid4()
    admin_id = uuid4()
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )
    repo = MockOrderRepo(orders_dict={order_id: order})
    use_case = GetOrderUseCase(order_repo=repo)

    result = use_case.execute(order_id=order_id, user_id=admin_id, is_admin=True)
    assert result.order.id == order_id
