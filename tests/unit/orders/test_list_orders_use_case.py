# ============================================================
"""
@file tests/unit/orders/test_list_orders_use_case.py
@author Marco Girotto
@brief Pruebas unitarias del caso de uso ListOrdersUseCase (RF-09, RN-07).

@see app/orders/application/use_cases.py
@see specs/orders/spec.md
"""
# ============================================================

from uuid import UUID, uuid4

from app.orders.domain.entities import Order, OrderStatus


# ============================================================
# Doble en memoria y pruebas de listado por cliente
# ============================================================


class MockOrderRepo:
    """
    @brief Doble en memoria de OrderRepository para listado por cliente.
    """

    def __init__(self, orders_dict=None):
        self._orders = orders_dict or {}

    def get_by_id(self, order_id: UUID):
        return self._orders.get(order_id)

    def list_by_customer(self, customer_id: UUID):
        return [o for o in self._orders.values() if o.customer_id == customer_id]

    def list_all(self):
        return list(self._orders.values())


def test_list_orders_returns_only_own_orders():
    """@brief Listar pedidos devuelve únicamente los del cliente autenticado."""
    from app.orders.application.use_cases import ListOrdersUseCase

    customer_id = uuid4()
    other_customer_id = uuid4()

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
    order3 = Order(
        id=uuid4(),
        customer_id=other_customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )

    repo = MockOrderRepo(
        orders_dict={
            order1.id: order1,
            order2.id: order2,
            order3.id: order3,
        }
    )
    use_case = ListOrdersUseCase(order_repo=repo)

    result = use_case.execute(user_id=customer_id)

    assert len(result.orders) == 2
    assert all(o.customer_id == customer_id for o in result.orders)


def test_list_orders_empty_when_no_orders():
    """@brief Listar pedidos retorna colección vacía cuando el cliente no tiene pedidos."""
    from app.orders.application.use_cases import ListOrdersUseCase

    customer_id = uuid4()

    repo = MockOrderRepo(orders_dict={})
    use_case = ListOrdersUseCase(order_repo=repo)

    result = use_case.execute(user_id=customer_id)

    assert result.orders == []


def test_list_orders_preserves_order_statuses():
    """@brief Listar pedidos conserva los estados DRAFT y CONFIRMED de los pedidos."""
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

    repo = MockOrderRepo(
        orders_dict={
            order_draft.id: order_draft,
            order_confirmed.id: order_confirmed,
        }
    )
    use_case = ListOrdersUseCase(order_repo=repo)

    result = use_case.execute(user_id=customer_id)

    statuses = {o.status for o in result.orders}
    assert OrderStatus.DRAFT in statuses
    assert OrderStatus.CONFIRMED in statuses


def test_list_orders_allows_admin_to_list_all_orders():
    """@brief ADMIN consulta todos los pedidos del sistema mediante list_all (RF-09)."""
    from app.orders.application.use_cases import ListOrdersUseCase

    c1, c2, admin_id = uuid4(), uuid4(), uuid4()
    o1 = Order(id=uuid4(), customer_id=c1, status=OrderStatus.DRAFT, items=[])
    o2 = Order(id=uuid4(), customer_id=c2, status=OrderStatus.CONFIRMED, items=[])
    repo = MockOrderRepo(orders_dict={o1.id: o1, o2.id: o2})
    use_case = ListOrdersUseCase(order_repo=repo)

    result = use_case.execute(user_id=admin_id, is_admin=True)
    assert {o.id for o in result.orders} == {o1.id, o2.id}
