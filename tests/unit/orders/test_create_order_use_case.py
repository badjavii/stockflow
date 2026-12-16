"""Tests para CreateOrderUseCase - Crear pedidos en DRAFT."""
import pytest
from uuid import uuid4, UUID
from decimal import Decimal

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.domain.exceptions import OrderNotFoundError
from app.orders.application.ports.order_repository import OrderRepository


class MockOrderRepo:
    """Mock repository para pruebas."""
    def __init__(self, orders_dict=None):
        self._orders = orders_dict or {}
        self.saved_orders = []

    def get_by_id(self, order_id: UUID):
        return self._orders.get(order_id)

    def save(self, order: Order) -> None:
        self.saved_orders.append(order)
        self._orders[order.id] = order
    
    def list_by_customer(self, customer_id: UUID):
        """Lista todos los pedidos de un cliente."""
        return [o for o in self._orders.values() if o.customer_id == customer_id]


def test_create_order_generates_uuid():
    """Crear orden genera un UUID único."""
    from app.orders.application.use_cases import CreateOrderUseCase
    
    repo = MockOrderRepo()
    use_case = CreateOrderUseCase(order_repo=repo)
    
    customer_id = uuid4()
    result = use_case.execute(customer_id=customer_id)
    
    assert result.order.id is not None
    assert isinstance(result.order.id, UUID)


def test_create_order_sets_draft_status():
    """Crear orden inicia con estado DRAFT."""
    from app.orders.application.use_cases import CreateOrderUseCase
    
    repo = MockOrderRepo()
    use_case = CreateOrderUseCase(order_repo=repo)
    
    customer_id = uuid4()
    result = use_case.execute(customer_id=customer_id)
    
    assert result.order.status == OrderStatus.DRAFT


def test_create_order_has_empty_items():
    """Crear orden inicia con lista de items vacía."""
    from app.orders.application.use_cases import CreateOrderUseCase
    
    repo = MockOrderRepo()
    use_case = CreateOrderUseCase(order_repo=repo)
    
    customer_id = uuid4()
    result = use_case.execute(customer_id=customer_id)
    
    assert result.order.items == []


def test_create_order_sets_customer_id():
    """Crear orden asigna el customer_id correcto."""
    from app.orders.application.use_cases import CreateOrderUseCase
    
    repo = MockOrderRepo()
    use_case = CreateOrderUseCase(order_repo=repo)
    
    customer_id = uuid4()
    result = use_case.execute(customer_id=customer_id)
    
    assert result.order.customer_id == customer_id


def test_create_order_sets_timestamps():
    """Crear orden establece timestamps."""
    from app.orders.application.use_cases import CreateOrderUseCase
    from datetime import datetime
    
    repo = MockOrderRepo()
    use_case = CreateOrderUseCase(order_repo=repo)
    
    customer_id = uuid4()
    result = use_case.execute(customer_id=customer_id)
    
    assert result.order.created_at is not None
    assert result.order.updated_at is not None
    assert isinstance(result.order.created_at, datetime)
    assert isinstance(result.order.updated_at, datetime)


def test_create_order_is_saved():
    """Crear orden persiste el nuevo pedido."""
    from app.orders.application.use_cases import CreateOrderUseCase
    
    repo = MockOrderRepo()
    use_case = CreateOrderUseCase(order_repo=repo)
    
    customer_id = uuid4()
    result = use_case.execute(customer_id=customer_id)
    
    # Verificar que se guardó
    assert len(repo.saved_orders) == 1
    assert repo.saved_orders[0].id == result.order.id
    # Verificar que el repo lo tiene disponible
    assert repo.get_by_id(result.order.id) is not None