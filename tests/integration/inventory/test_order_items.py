# ============================================================
"""
@file tests/integration/inventory/test_order_items.py
@author Gustavo Morales, Javier Otero
@brief Incorporación autenticada sobre pedidos persistidos con Identity real.
@details Protege el saldo, la propiedad del cliente y el precio snapshot inicial.
@see specs/inventory/RF-05/task.md
@see specs/integration/plan.md
"""
# ============================================================

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.identity.adapters.outbound.jwt_token_service import PyJWTTokenService
from app.identity.domain.models import Role


def test_add_item(database, catalog, issue_real_identity, draft_order, api_app):
    """@brief Comprueba permisos reales, propiedad anti-suplantación, disponibilidad y persistencia."""
    admin_id, _ = issue_real_identity("ADMIN", None)
    owner_id, _ = issue_real_identity("CUSTOMER", None)
    other_id, _ = issue_real_identity("CUSTOMER", None)
    order = draft_order(owner_id)
    path = f"/orders/{order}/items"

    with catalog("ADMIN", admin_id) as client:
        product = client.post("/products", json={"name": "Caja", "price": "2.50", "stock": 3}).json()
        data = {"product_id": product["id"], "quantity": 1}
        assert client.post(path, json=data).status_code == 403
    with TestClient(api_app) as client:
        anon_resp = client.post(path, json=data)
        assert anon_resp.status_code == 401
        assert anon_resp.headers["www-authenticate"] == "Bearer"
    with catalog("CUSTOMER", other_id) as client:
        assert client.post(path, json=data).status_code == 403
        # Intento de suplantación mediante query param o campo adicional no altera propiedad.
        assert client.post(f"{path}?user_id={owner_id}", json=data).status_code == 403
    with catalog("CUSTOMER", owner_id) as client:
        assert client.post(f"/orders/{uuid4()}/items", json=data).status_code == 404
        for changes, status in (
            ({"quantity": 0}, 400),
            ({"quantity": -2}, 400),
            ({"quantity": 4}, 422),
            ({"product_id": str(uuid4())}, 422),
            ({"quantity": 1.5}, 422),
            ({"quantity": 2_147_483_648}, 422),
            ({"unit_price": "0.01"}, 422),
            ({"tax_rate": "0.10"}, 422),
        ):
            assert client.post(path, json={**data, **changes}).status_code == status
        assert client.post(path, json=data).status_code == 200
        # Modificar precio del catálogo después del alta no altera el precio histórico de la línea.
        with database.begin() as conn:
            conn.execute(
                text("UPDATE products SET price = 9.00 WHERE id = :id"),
                {"id": product["id"]},
            )
        repeat = client.post(path, json=data)
        assert repeat.status_code == 200
        item, = repeat.json()["items"]
        assert item["quantity"] == 2
        assert Decimal(item["unit_price"]) == Decimal("2.50")
        assert Decimal(repeat.json()["total"]) == Decimal("5.00")
        # Validación de cantidad acumulada: ya hay 2 unidades y stock=3, pedir 2 más (4>3) -> 422.
        assert client.post(path, json={"product_id": product["id"], "quantity": 2}).status_code == 422
        assert client.get("/products").json()[0]["stock"] == 3
        with database.begin() as conn:
            conn.execute(text("UPDATE orders SET status='CONFIRMED' WHERE id=:id"), {"id": order})
        assert client.post(path, json=data).status_code == 409
    with database.connect() as conn:
        assert conn.execute(text("SELECT quantity FROM order_items")).scalar_one() == 2


def test_order_items_rejects_expired_inactive_role_changed_and_deleted_users(
    database,
    api_app,
    integration_settings,
    issue_real_identity,
    draft_order,
):
    """@brief Rechaza 401 en escrituras de Orders por expiración, inactividad, cambio de rol o borrado."""
    admin_id, admin_token = issue_real_identity("ADMIN", None)
    owner_id, owner_token = issue_real_identity("CUSTOMER", None)
    deleted_id, deleted_token = issue_real_identity("CUSTOMER", None)
    order_id = draft_order(owner_id)

    with TestClient(api_app) as client:
        prod_resp = client.post(
            "/products",
            json={"name": "Cuaderno", "price": "5.00", "stock": 10},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert prod_resp.status_code == 201
        payload = {
            "product_id": prod_resp.json()["id"],
            "quantity": 1,
        }
        path = f"/orders/{order_id}/items"

        # Token expirado determinista con solicitud válida -> 401
        expired_token = PyJWTTokenService(
            integration_settings.jwt_secret_key_value,
            expire_minutes=5,
            clock=lambda: datetime.now(timezone.utc) - timedelta(minutes=10),
        ).create_access_token(owner_id, Role.CUSTOMER)
        expired_resp = client.post(
            path, json=payload, headers={"Authorization": f"Bearer {expired_token}"}
        )
        assert expired_resp.status_code == 401
        assert expired_resp.headers["www-authenticate"] == "Bearer"

        # Cuenta eliminada sin referencias FK -> 401
        with database.begin() as conn:
            conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": deleted_id})
        deleted_resp = client.post(
            path, json=payload, headers={"Authorization": f"Bearer {deleted_token}"}
        )
        assert deleted_resp.status_code == 401
        assert deleted_resp.headers["www-authenticate"] == "Bearer"

        # Cuenta inactiva -> 401
        with database.begin() as conn:
            conn.execute(text("UPDATE users SET is_active = false WHERE id = :id"), {"id": owner_id})
        inactive_resp = client.post(
            path, json=payload, headers={"Authorization": f"Bearer {owner_token}"}
        )
        assert inactive_resp.status_code == 401
        assert inactive_resp.headers["www-authenticate"] == "Bearer"

        # Cambio de rol en BD -> 401
        with database.begin() as conn:
            conn.execute(text("UPDATE users SET is_active = true WHERE id = :id"), {"id": owner_id})
            conn.execute(text("UPDATE users SET role = 'CUSTOMER' WHERE id = :id"), {"id": admin_id})
            conn.execute(text("UPDATE users SET role = 'ADMIN' WHERE id = :id"), {"id": owner_id})
        role_changed_resp = client.post(
            path, json=payload, headers={"Authorization": f"Bearer {owner_token}"}
        )
        assert role_changed_resp.status_code == 401
        assert role_changed_resp.headers["www-authenticate"] == "Bearer"


def test_order_lock(database):
    """@brief Una segunda escritura no puede adquirir el pedido hasta el cierre."""
    import pytest
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.orm import Session

    from app.orders.adapters.outbound.persistence.repository import LockedOrderRepository

    owner, order = uuid4(), uuid4()
    with database.begin() as conn:
        conn.execute(
            text("INSERT INTO users(id,email,hashed_password) VALUES (:id,'owner@example.invalid','unused')"),
            {"id": owner},
        )
        conn.execute(
            text("INSERT INTO orders(id,customer_id) VALUES (:id,:owner)"),
            {"id": order, "owner": owner},
        )
    with Session(database) as session, session.begin():
        assert LockedOrderRepository(session).get_by_id(order).id == order
        with pytest.raises(OperationalError) as error, database.begin() as other:
            other.execute(text("SELECT id FROM orders WHERE id=:id FOR UPDATE NOWAIT"), {"id": order})
        assert error.value.orig.sqlstate == "55P03"
