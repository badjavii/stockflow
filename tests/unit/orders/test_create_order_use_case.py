# ============================================================
"""
@file tests/unit/orders/test_create_order_use_case.py
@author Marco Girotto
@brief Pruebas unitarias del caso de uso CreateOrderUseCase (RF-07).

@see app/orders/application/use_cases.py
@see specs/orders/spec.md
"""
# ============================================================

from uuid import UUID, uuid4


from app.orders.domain.entities import Order, OrderStatus


# ============================================================
# Dobles en memoria y pruebas de creación de pedidos
# ============================================================


class MockOrderRepo:
    """
    @brief Doble en memoria de OrderRepository para pruebas de creación.
    """

    def __init__(self, orders_dict=None):
        self._orders = orders_dict or {}
        self.saved_orders = []

    def get_by_id(self, order_id: UUID):
        return self._orders.get(order_id)

    def save(self, order: Order) -> None:
        self.saved_orders.append(order)
        self._orders[order.id] = order

    def list_by_customer(self, customer_id: UUID):
        """Lista todos los pedidos asociados al cliente indicado."""
        return [o for o in self._orders.values() if o.customer_id == customer_id]


def test_create_order_generates_uuid():
    """@brief Crear orden genera un UUID válido y no nulo."""
    from app.orders.application.use_cases import CreateOrderUseCase

    repo = MockOrderRepo()
    use_case = CreateOrderUseCase(order_repo=repo)

    customer_id = uuid4()
    result = use_case.execute(customer_id=customer_id)

    assert result.order.id is not None
    assert isinstance(result.order.id, UUID)


def test_create_order_sets_draft_status():
    """@brief Crear orden inicializa el estado en DRAFT."""
    from app.orders.application.use_cases import CreateOrderUseCase

    repo = MockOrderRepo()
    use_case = CreateOrderUseCase(order_repo=repo)

    customer_id = uuid4()
    result = use_case.execute(customer_id=customer_id)

    assert result.order.status == OrderStatus.DRAFT


def test_create_order_has_empty_items():
    """@brief Crear orden inicializa la colección de líneas vacía."""
    from app.orders.application.use_cases import CreateOrderUseCase

    repo = MockOrderRepo()
    use_case = CreateOrderUseCase(order_repo=repo)

    customer_id = uuid4()
    result = use_case.execute(customer_id=customer_id)

    assert result.order.items == []


def test_create_order_sets_customer_id():
    """@brief Crear orden asigna correctamente el customer_id del propietario."""
    from app.orders.application.use_cases import CreateOrderUseCase

    repo = MockOrderRepo()
    use_case = CreateOrderUseCase(order_repo=repo)

    customer_id = uuid4()
    result = use_case.execute(customer_id=customer_id)

    assert result.order.customer_id == customer_id


def test_create_order_sets_timestamps():
    """@brief Crear orden inicializa las marcas temporales created_at y updated_at en UTC."""
    from datetime import datetime, timedelta, timezone

    from app.orders.application.use_cases import CreateOrderUseCase

    repo = MockOrderRepo()
    use_case = CreateOrderUseCase(order_repo=repo)

    customer_id = uuid4()
    result = use_case.execute(customer_id=customer_id)

    assert result.order.created_at is not None
    assert result.order.updated_at is not None
    assert isinstance(result.order.created_at, datetime)
    assert isinstance(result.order.updated_at, datetime)
    assert result.order.created_at.tzinfo is timezone.utc
    assert result.order.updated_at.utcoffset() == timedelta(0)


def test_create_order_is_saved():
    """@brief Crear orden guarda y deja recuperable el nuevo pedido en el repositorio."""
    from app.orders.application.use_cases import CreateOrderUseCase

    repo = MockOrderRepo()
    use_case = CreateOrderUseCase(order_repo=repo)

    customer_id = uuid4()
    result = use_case.execute(customer_id=customer_id)

    assert len(repo.saved_orders) == 1
    assert repo.saved_orders[0].id == result.order.id
    assert repo.get_by_id(result.order.id) is not None
