# ============================================================
"""
@file tests/unit/orders/adapters/test_orders_router.py
@author Marco Girotto, Gustavo Morales
@brief Pruebas unitarias del router HTTP de Orders sobre aplicación de prueba aislada.

@see app/orders/adapters/inbound/http/router.py
@see specs/orders/spec.md
"""
# ============================================================

import pytest
from uuid import uuid4, UUID
from decimal import Decimal
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.domain.exceptions import (
    EmptyOrderError,
    AlreadyConfirmedOrderError,
    InsufficientStockError,
    OrderNotFoundError,
    UnauthorizedOrderAccessError,
    InvalidQuantityError,
)

from fastapi import FastAPI
from app.orders.adapters.inbound.http import router as orders_http
from app.orders.adapters.inbound.http.router import (
    set_order_repo_for_testing,
    set_inventory_port_for_testing,
)


# Las rutas con dobles pertenecen únicamente a esta aplicación de prueba.
app = FastAPI()
app.include_router(orders_http.router)
app.include_router(orders_http.items_router)
app.dependency_overrides[orders_http.customer_id] = lambda: orders_http.get_current_user_id()
app.dependency_overrides[orders_http.confirmation_use_case] = orders_http.get_confirm_order_use_case
app.dependency_overrides[orders_http.item_use_case] = orders_http.get_add_item_use_case


class MockOrderRepo:
    """
    @brief Doble en memoria de OrderRepository para pruebas HTTP aisladas.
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
        return [o for o in self._orders.values() if o.customer_id == customer_id]


class MockInventoryPort:
    """
    @brief Doble en memoria de InventoryPort para pruebas HTTP aisladas.
    """
    def __init__(self):
        self.deducted_items = []
        self.raise_error = None
        self.check_result = True

    def check_availability(self, product_id: UUID, quantity: int) -> bool:
        if self.raise_error:
            raise self.raise_error
        return self.check_result

    def reserve(self, product_id: UUID, quantity: int) -> None:
        if self.raise_error:
            raise self.raise_error
        self.deducted_items.append((product_id, quantity))

    def release(self, product_id: UUID, quantity: int) -> None:
        pass

    def deduct_stock(self, items):
        if self.raise_error:
            raise self.raise_error
        self.deducted_items = items


def setup_test_dependencies(mock_repo, mock_inventory):
    """Configura las dependencias para pruebas."""
    set_order_repo_for_testing(mock_repo)
    set_inventory_port_for_testing(mock_inventory)


def test_post_create_order_201_created():
    """Crear pedido devuelve 201 y pedido en DRAFT."""
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    
    mock_repo = MockOrderRepo()
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.post("/orders")
    
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "DRAFT"
    assert data["customer_id"] == str(customer_id)
    assert data["items"] == []
    assert len(mock_repo.saved_orders) == 1


def test_post_create_order_returns_order_with_id():
    """Crear pedido retorna un pedido con UUID generado."""
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    
    mock_repo = MockOrderRepo()
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.post("/orders")
    
    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    # Verificar que es un UUID válido
    UUID(data["id"])


def test_post_add_item_200_ok():
    """Agregar ítem válido devuelve 200 y pedido actualizado."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    product_id = uuid4()
    
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )
    
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.post(
                f"/orders/{order_id}/items",
                json={
                    "product_id": str(product_id),
                    "quantity": 2,
                    "unit_price": "10.00",
                    "tax_rate": "0.1600",
                }
            )
    
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(order_id)
    assert len(data["items"]) == 1
    assert data["items"][0]["product_id"] == str(product_id)
    assert data["items"][0]["quantity"] == 2
    assert data["items"][0]["unit_price"] == "10.00"
    assert data["items"][0]["tax_rate"] == "0.1600"


def test_post_add_item_400_invalid_quantity():
    """Agregar ítem con cantidad 0 devuelve 400."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )
    
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.post(
                f"/orders/{order_id}/items",
                json={
                    "product_id": str(uuid4()),
                    "quantity": 0,  # Inválido
                    "unit_price": "10.00",
                    "tax_rate": "0.1600",
                }
            )
    
    assert response.status_code == 400


def test_post_add_item_400_negative_quantity():
    """Agregar ítem con cantidad negativa devuelve 400."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )
    
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.post(
                f"/orders/{order_id}/items",
                json={
                    "product_id": str(uuid4()),
                    "quantity": -1,
                    "unit_price": "10.00",
                    "tax_rate": "0.1600",
                }
            )
    
    assert response.status_code == 400


def test_post_add_item_409_confirmed_order():
    """Agregar ítem a pedido confirmado devuelve 409."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    product_id = uuid4()
    
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.CONFIRMED,  # Ya confirmado
        items=[],
    )
    
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.post(
                f"/orders/{order_id}/items",
                json={
                    "product_id": str(product_id),
                    "quantity": 1,
                    "unit_price": "10.00",
                    "tax_rate": "0.1600",
                }
            )
    
    assert response.status_code == 409


def test_post_add_item_422_insufficient_stock():
    """Agregar ítem sin stock devuelve 422."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    product_id = uuid4()
    
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )
    
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    mock_inventory.check_result = False  # Sin stock
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.post(
                f"/orders/{order_id}/items",
                json={
                    "product_id": str(product_id),
                    "quantity": 1,
                    "unit_price": "10.00",
                    "tax_rate": "0.1600",
                }
            )
    
    assert response.status_code == 422


def test_post_add_item_403_unauthorized():
    """Agregar ítem a pedido de otro usuario devuelve 403."""
    order_id = uuid4()
    customer_id = uuid4()
    other_user_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    product_id = uuid4()
    
    order = Order(
        id=order_id,
        customer_id=customer_id,  # Dueño es otro
        status=OrderStatus.DRAFT,
        items=[],
    )
    
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=other_user_id):
        with TestClient(app) as client:
            response = client.post(
                f"/orders/{order_id}/items",
                json={
                    "product_id": str(product_id),
                    "quantity": 1,
                    "unit_price": "10.00",
                    "tax_rate": "0.1600",
                }
            )
    
    assert response.status_code == 403


def test_get_order_200_ok():
    """Consultar pedido propio devuelve 200."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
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
    
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.get(f"/orders/{order_id}")
    
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(order_id)
    assert data["customer_id"] == str(customer_id)
    assert data["status"] == "DRAFT"
    assert len(data["items"]) == 1


def test_get_order_404_not_found():
    """Consultar pedido inexistente devuelve 404."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    
    mock_repo = MockOrderRepo(orders_dict={})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.get(f"/orders/{order_id}")
    
    assert response.status_code == 404


def test_get_order_403_unauthorized():
    """Consultar pedido de otro usuario devuelve 403."""
    order_id = uuid4()
    customer_id = uuid4()
    other_user_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    
    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],
    )
    
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=other_user_id):
        with TestClient(app) as client:
            response = client.get(f"/orders/{order_id}")
    
    assert response.status_code == 403


def test_list_orders_200_ok():
    """Listar pedidos propios devuelve 200."""
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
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
        customer_id=other_customer_id,  # De otro usuario
        status=OrderStatus.DRAFT,
        items=[],
    )
    
    mock_repo = MockOrderRepo(orders_dict={
        order1.id: order1,
        order2.id: order2,
        order3.id: order3,
    })
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.get("/orders")
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2  # Solo los del usuario autenticado
    assert all(o["customer_id"] == str(customer_id) for o in data)


def test_list_orders_200_empty():
    """Listar pedidos sin pedidos devuelve lista vacía."""
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    
    mock_repo = MockOrderRepo(orders_dict={})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.get("/orders")
    
    assert response.status_code == 200
    data = response.json()
    assert data == []


# Tests existentes de confirmación
def test_post_confirm_order_200_ok():
    """Confirmación exitosa devuelve 200 y pedido confirmado."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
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

    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.post(f"/orders/{order_id}/confirm")

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(order_id)
    assert data["status"] == "CONFIRMED"
    assert order.status == OrderStatus.CONFIRMED
    assert len(mock_repo.saved_orders) == 1


def test_post_confirm_order_400_empty_order():
    """Pedido vacío devuelve 400 Bad Request."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")

    order = Order(
        id=order_id,
        customer_id=customer_id,
        status=OrderStatus.DRAFT,
        items=[],  # Vacío
    )

    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.post(f"/orders/{order_id}/confirm")

    assert response.status_code == 400


def test_post_confirm_order_404_not_found():
    """Pedido no encontrado devuelve 404."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")

    mock_repo = MockOrderRepo(orders_dict={})  # Vacío
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.post(f"/orders/{order_id}/confirm")

    assert response.status_code == 404


def test_post_confirm_order_409_already_confirmed():
    """Re-confirmación devuelve 409 Conflict."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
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
        status=OrderStatus.CONFIRMED,  # Ya confirmado
        items=[item],
    )

    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.post(f"/orders/{order_id}/confirm")

    assert response.status_code == 409


def test_post_confirm_order_422_insufficient_stock():
    """Stock insuficiente devuelve 422 Unprocessable Entity."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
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

    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    mock_inventory.raise_error = InsufficientStockError("Insufficient stock")
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=customer_id):
        with TestClient(app) as client:
            response = client.post(f"/orders/{order_id}/confirm")

    assert response.status_code == 422


def test_post_confirm_order_403_forbidden():
    """Usuario no autorizado devuelve 403 Forbidden."""
    order_id = uuid4()
    customer_id = uuid4()
    other_user_id = UUID("550e8400-e29b-41d4-a716-446655440000")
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
        customer_id=customer_id,  # Propietario es customer_id
        status=OrderStatus.DRAFT,
        items=[item],
    )

    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory)
    
    with patch("app.orders.adapters.inbound.http.router.get_current_user_id", return_value=other_user_id):
        with TestClient(app) as client:
            response = client.post(f"/orders/{order_id}/confirm")

    assert response.status_code == 403