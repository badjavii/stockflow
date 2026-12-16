# ============================================================
"""
@file tests/integration/inventory/test_order_items.py
@author Gustavo Morales
@brief Incorporación autenticada sobre pedidos persistidos.
@details Protege el saldo y el precio inicial de los ítems repetidos.
@see specs/inventory/RF-05/task.md
"""
# ============================================================

from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app


def test_add_item(database, catalog):
    """@brief Comprueba permisos, disponibilidad, estado y persistencia de ítems."""
    owner, order = uuid4(), uuid4()
    with database.begin() as conn:
        conn.execute(text("INSERT INTO users(id,email,hashed_password) VALUES (:id,'test@example.invalid','unused')"), {"id": owner})
        conn.execute(text("INSERT INTO orders(id, customer_id) VALUES (:id,:owner)"),
                     {"id": order, "owner": owner})
    path = f"/orders/{order}/items"
    with catalog("ADMIN", uuid4()) as client:
        product = client.post("/products", json={"name": "Caja", "price": "2.50", "stock": 3}).json()
        data = {"product_id": product["id"], "unit_price": "2.50", "quantity": 1, "tax_rate": "0.1"}
        assert client.post(path, json=data).status_code == 403
    with TestClient(app) as client:
        assert client.post(path, json=data).status_code == 401
    with catalog("CUSTOMER", uuid4()) as client:
        assert client.post(path, json=data).status_code == 403
    with catalog("CUSTOMER", owner) as client:
        assert client.post(f"/orders/{uuid4()}/items", json=data).status_code == 404
        for changes, status in (({"quantity": 0}, 400), ({"quantity": 4}, 422),
                                ({"product_id": str(uuid4())}, 422), ({"quantity": 1.5}, 422)):
            assert client.post(path, json={**data, **changes}).status_code == status
        assert client.post(path, json=data).status_code == 200
        repeat = client.post(path, json={**data, "unit_price": "9", "tax_rate": "0"})
        assert repeat.status_code == 200
        item, = repeat.json()["items"]
        assert item["quantity"] == 2
        assert Decimal(item["unit_price"]) == Decimal("2.50")
        assert Decimal(item["tax_rate"]) == Decimal("0.1")
        assert client.get("/products").json() == [product]
        with database.begin() as conn:
            conn.execute(text("UPDATE orders SET status='CONFIRMED' WHERE id=:id"), {"id": order})
        assert client.post(path, json=data).status_code == 409
    with database.connect() as conn:
        assert conn.execute(text("SELECT quantity FROM order_items")).scalar_one() == 2


def test_order_lock(database):
    """@brief Una segunda escritura no puede adquirir el pedido hasta el cierre."""
    import pytest
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.orm import Session

    from app.orders.adapters.outbound.persistence.repository import LockedOrderRepository

    owner, order = uuid4(), uuid4()
    with database.begin() as conn:
        conn.execute(text("INSERT INTO users(id,email,hashed_password) VALUES (:id,'owner@example.invalid','unused')"), {"id": owner})
        conn.execute(text("INSERT INTO orders(id,customer_id) VALUES (:id,:owner)"),
                     {"id": order, "owner": owner})
    with Session(database) as session, session.begin():
        assert LockedOrderRepository(session).get_by_id(order).id == order
        with pytest.raises(OperationalError) as error, database.begin() as other:
            other.execute(text("SELECT id FROM orders WHERE id=:id FOR UPDATE NOWAIT"), {"id": order})
        assert error.value.orig.sqlstate == "55P03"
