# ============================================================
"""
@file tests/unit/orders/adapters/test_orders_router.py
@author Marco Girotto, Gustavo Morales, Javier Otero
@brief Pruebas unitarias del router consolidado de Orders sobre aplicación de prueba aislada.

@see app/orders/adapters/inbound/http/router.py
@see specs/orders/spec.md
@see specs/integration/spec.md
"""
# ============================================================

from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.identity.adapters.inbound.dependencies import get_current_user
from app.identity.domain.models import AuthenticatedUser, Role
from app.orders.adapters.inbound.http import router as orders_http
from app.orders.application.use_cases import (
    AddItemToOrderUseCase,
    ConfirmOrderUseCase,
    CreateOrderUseCase,
    GetOrderUseCase,
    ListOrdersUseCase,
)
from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.domain.exceptions import InsufficientStockError


# Las rutas con dobles pertenecen únicamente a esta aplicación de prueba.
app = FastAPI()
app.include_router(orders_http.router)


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

    def list_all(self):
        return list(self._orders.values())


class MockInventoryPort:
    """
    @brief Doble en memoria de InventoryPort para pruebas HTTP aisladas.
    """

    def __init__(self):
        self.deducted_items = []
        self.raise_error = None
        self.check_result = True

    def get_unit_price(self, product_id: UUID) -> Decimal:
        if self.raise_error:
            raise self.raise_error
        return Decimal("10.00")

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


def setup_test_dependencies(
    mock_repo: MockOrderRepo,
    mock_inventory: MockInventoryPort,
    actor_id: UUID,
    role: Role = Role.CUSTOMER,
) -> None:
    """@brief Inyecta dobles y actor autenticado simulado sobre la app de prueba aislada."""

    def _fake_customer_id() -> UUID:
        if role != Role.CUSTOMER:
            raise HTTPException(status_code=403, detail="Customer role required")
        return actor_id

    app.dependency_overrides[orders_http.customer_id] = _fake_customer_id
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        user_id=actor_id,
        role=role,
    )
    app.dependency_overrides[orders_http.create_order_use_case] = lambda: CreateOrderUseCase(
        mock_repo
    )
    app.dependency_overrides[orders_http.item_use_case] = lambda: AddItemToOrderUseCase(
        mock_repo, mock_inventory
    )
    app.dependency_overrides[orders_http.get_order_use_case] = lambda: GetOrderUseCase(mock_repo)
    app.dependency_overrides[orders_http.list_orders_use_case] = lambda: ListOrdersUseCase(
        mock_repo
    )
    app.dependency_overrides[orders_http.confirmation_use_case] = lambda: ConfirmOrderUseCase(
        mock_repo, mock_inventory
    )


def test_post_create_order_201_created():
    """Crear pedido devuelve 201 y pedido en DRAFT."""
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    mock_repo = MockOrderRepo()
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.post("/orders")

    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "DRAFT"
    assert data["customer_id"] == str(customer_id)
    assert Decimal(data["total"]) == Decimal("0.00")
    assert data["items"] == []
    assert len(mock_repo.saved_orders) == 1


def test_post_create_order_returns_order_with_id():
    """Crear pedido retorna un pedido con UUID generado."""
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    mock_repo = MockOrderRepo()
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.post("/orders")

    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    UUID(data["id"])


def test_post_add_item_200_ok():
    """Agregar ítem válido devuelve 200 y pedido actualizado."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    product_id = uuid4()
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.post(
            f"/orders/{order_id}/items",
            json={
                "product_id": str(product_id),
                "quantity": 2,
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(order_id)
    assert len(data["items"]) == 1
    assert data["items"][0]["product_id"] == str(product_id)
    assert data["items"][0]["quantity"] == 2
    assert data["items"][0]["unit_price"] == "10.00"
    assert Decimal(data["total"]) == Decimal("20.00")


def test_post_add_item_422_rejects_client_price_manipulation_and_int4_overflow():
    """Rechaza 422 si el cliente envía unit_price, tax_rate o cantidad fuera de rango PostgreSQL."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        for bad_body in (
            {"product_id": str(uuid4()), "quantity": 1, "unit_price": "0.01"},
            {"product_id": str(uuid4()), "quantity": 1, "tax_rate": "0.16"},
            {"product_id": str(uuid4()), "quantity": 2_147_483_648},
            {"product_id": str(uuid4()), "quantity": True},
        ):
            assert client.post(f"/orders/{order_id}/items", json=bad_body).status_code == 422


def test_post_add_item_400_invalid_quantity():
    """Agregar ítem con cantidad 0 devuelve 400."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.post(
            f"/orders/{order_id}/items",
            json={
                "product_id": str(uuid4()),
                "quantity": 0,
            },
        )

    assert response.status_code == 400


def test_post_add_item_400_negative_quantity():
    """Agregar ítem con cantidad negativa devuelve 400."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.post(
            f"/orders/{order_id}/items",
            json={
                "product_id": str(uuid4()),
                "quantity": -1,
            },
        )

    assert response.status_code == 400


def test_post_add_item_409_confirmed_order():
    """Agregar ítem a pedido confirmado devuelve 409."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.CONFIRMED, items=[])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.post(
            f"/orders/{order_id}/items",
            json={
                "product_id": str(uuid4()),
                "quantity": 1,
            },
        )

    assert response.status_code == 409


def test_post_add_item_422_insufficient_stock():
    """Agregar ítem sin stock devuelve 422."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    mock_inventory.check_result = False
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.post(
            f"/orders/{order_id}/items",
            json={
                "product_id": str(uuid4()),
                "quantity": 1,
            },
        )

    assert response.status_code == 422


def test_post_add_item_403_unauthorized():
    """Agregar ítem a pedido de otro usuario devuelve 403."""
    order_id = uuid4()
    customer_id = uuid4()
    other_user_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, other_user_id)

    with TestClient(app) as client:
        response = client.post(
            f"/orders/{order_id}/items",
            json={
                "product_id": str(uuid4()),
                "quantity": 1,
            },
        )

    assert response.status_code == 403


def test_get_order_200_ok():
    """Consultar pedido propio devuelve 200."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    item = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=2,
    )
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[item])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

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
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.get(f"/orders/{order_id}")

    assert response.status_code == 404


def test_get_order_403_unauthorized():
    """Consultar pedido de otro usuario devuelve 403."""
    order_id = uuid4()
    customer_id = uuid4()
    other_user_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, other_user_id)

    with TestClient(app) as client:
        response = client.get(f"/orders/{order_id}")

    assert response.status_code == 403


def test_list_orders_200_ok():
    """Listar pedidos propios devuelve 200."""
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    other_customer_id = uuid4()
    order1 = Order(id=uuid4(), customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    order2 = Order(id=uuid4(), customer_id=customer_id, status=OrderStatus.CONFIRMED, items=[])
    order3 = Order(id=uuid4(), customer_id=other_customer_id, status=OrderStatus.DRAFT, items=[])
    mock_repo = MockOrderRepo(
        orders_dict={order1.id: order1, order2.id: order2, order3.id: order3}
    )
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.get("/orders")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert all(o["customer_id"] == str(customer_id) for o in data)


def test_list_orders_200_empty():
    """Listar pedidos sin pedidos devuelve lista vacía."""
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    mock_repo = MockOrderRepo(orders_dict={})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.get("/orders")

    assert response.status_code == 200
    assert response.json() == []


def test_post_confirm_order_200_ok():
    """Confirmación exitosa devuelve 200 y pedido confirmado."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    item = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=1,
    )
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[item])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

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
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.post(f"/orders/{order_id}/confirm")

    assert response.status_code == 400


def test_post_confirm_order_404_not_found():
    """Pedido no encontrado devuelve 404."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    mock_repo = MockOrderRepo(orders_dict={})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.post(f"/orders/{order_id}/confirm")

    assert response.status_code == 404


def test_post_confirm_order_409_already_confirmed():
    """Re-confirmación devuelve 409 Conflict."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    item = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=1,
    )
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.CONFIRMED, items=[item])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.post(f"/orders/{order_id}/confirm")

    assert response.status_code == 409


def test_post_confirm_order_422_insufficient_stock():
    """Stock insuficiente devuelve 422 Unprocessable Content."""
    order_id = uuid4()
    customer_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    item = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=1,
    )
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[item])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    mock_inventory.raise_error = InsufficientStockError("Insufficient stock")
    setup_test_dependencies(mock_repo, mock_inventory, customer_id)

    with TestClient(app) as client:
        response = client.post(f"/orders/{order_id}/confirm")

    assert response.status_code == 422


def test_post_confirm_order_403_forbidden():
    """Usuario no autorizado devuelve 403 Forbidden."""
    order_id = uuid4()
    customer_id = uuid4()
    other_user_id = UUID("550e8400-e29b-41d4-a716-446655440000")
    item = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=1,
    )
    order = Order(id=order_id, customer_id=customer_id, status=OrderStatus.DRAFT, items=[item])
    mock_repo = MockOrderRepo(orders_dict={order_id: order})
    mock_inventory = MockInventoryPort()
    setup_test_dependencies(mock_repo, mock_inventory, other_user_id)

    with TestClient(app) as client:
        response = client.post(f"/orders/{order_id}/confirm")

    assert response.status_code == 403
