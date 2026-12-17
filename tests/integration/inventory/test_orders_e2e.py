# ============================================================
"""
@file tests/integration/inventory/test_orders_e2e.py
@author Javier Otero
@brief Pruebas integradas HTTP de Orders completo y flujo E2E en PostgreSQL 17.
@details Verifica POST /orders, GET /orders, GET /orders/{order_id}, cálculo de
         totales RN-06, autorización por perfil y ciclo E2E completo.
@see specs/integration/spec.md
@see specs/integration/plan.md
"""
# ============================================================

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.identity.adapters.outbound.jwt_token_service import PyJWTTokenService
from app.identity.domain.models import Role


def test_orders_crud_and_role_permissions_integration(
    api_app,
    issue_real_identity,
):
    """@brief Verifica POST /orders, GET /orders y GET /orders/{order_id} con Identity real."""
    _, admin_token = issue_real_identity("ADMIN", None)
    cust1_id, cust1_token = issue_real_identity("CUSTOMER", None)
    cust2_id, cust2_token = issue_real_identity("CUSTOMER", None)

    with TestClient(api_app) as client:
        # Sin autenticación -> 401
        for method, path in (
            ("POST", "/orders"),
            ("GET", "/orders"),
            ("GET", f"/orders/{uuid4()}"),
        ):
            resp = client.request(method, path)
            assert resp.status_code == 401
            assert resp.headers["www-authenticate"] == "Bearer"

        # ADMIN no puede crear pedidos (403)
        admin_create = client.post(
            "/orders", headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert admin_create.status_code == 403

        # CUSTOMER 1 y CUSTOMER 2 crean sus propios pedidos (201) con total "0.00"
        o1_resp = client.post(
            "/orders", headers={"Authorization": f"Bearer {cust1_token}"}
        )
        assert o1_resp.status_code == 201
        o1 = o1_resp.json()
        assert o1["customer_id"] == str(cust1_id)
        assert o1["status"] == "DRAFT"
        assert Decimal(o1["total"]) == Decimal("0.00")

        o2_resp = client.post(
            "/orders", headers={"Authorization": f"Bearer {cust2_token}"}
        )
        assert o2_resp.status_code == 201
        o2 = o2_resp.json()
        assert o2["customer_id"] == str(cust2_id)

        # CUSTOMER solo lista y ve sus pedidos propios (RN-07)
        list1 = client.get("/orders", headers={"Authorization": f"Bearer {cust1_token}"})
        assert list1.status_code == 200
        assert [row["id"] for row in list1.json()] == [o1["id"]]
        assert Decimal(list1.json()[0]["total"]) == Decimal("0.00")

        own_detail = client.get(
            f"/orders/{o1['id']}", headers={"Authorization": f"Bearer {cust1_token}"}
        )
        assert own_detail.status_code == 200
        assert own_detail.json()["id"] == o1["id"]

        foreign_detail = client.get(
            f"/orders/{o2['id']}", headers={"Authorization": f"Bearer {cust1_token}"}
        )
        assert foreign_detail.status_code == 403

        # ADMIN consulta todos los pedidos y detalles del sistema (RF-09)
        admin_list = client.get(
            "/orders", headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert admin_list.status_code == 200
        assert {row["id"] for row in admin_list.json()} == {o1["id"], o2["id"]}

        admin_detail_1 = client.get(
            f"/orders/{o1['id']}", headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert admin_detail_1.status_code == 200
        assert admin_detail_1.json()["customer_id"] == str(cust1_id)

        admin_detail_2 = client.get(
            f"/orders/{o2['id']}", headers={"Authorization": f"Bearer {admin_token}"}
        )
        assert admin_detail_2.status_code == 200
        assert admin_detail_2.json()["customer_id"] == str(cust2_id)

        # Pedido inexistente -> 404 para ADMIN y CUSTOMER
        assert (
            client.get(
                f"/orders/{uuid4()}", headers={"Authorization": f"Bearer {admin_token}"}
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/orders/{uuid4()}", headers={"Authorization": f"Bearer {cust1_token}"}
            ).status_code
            == 404
        )


def test_full_end_to_end_stockflow_api_and_auth_matrix(
    database,
    api_app,
    integration_settings,
    issue_real_identity,
):
    """
    @brief Recorre de extremo a extremo todos los flujos de la API real y la matriz 401.
    """
    # 1-2. Bootstrap ADMIN y registro/autenticación de dos CUSTOMER exclusivamente vía API.
    admin_id, admin_token = issue_real_identity("ADMIN", None)
    cust1_id, cust1_token = issue_real_identity("CUSTOMER", None)
    cust2_id, cust2_token = issue_real_identity("CUSTOMER", None)
    ephemeral_id, ephemeral_token = issue_real_identity("CUSTOMER", None)

    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    cust1_headers = {"Authorization": f"Bearer {cust1_token}"}
    cust2_headers = {"Authorization": f"Bearer {cust2_token}"}

    with TestClient(api_app) as client:
        # 3. Creación administrativa de productos.
        p1_resp = client.post(
            "/products",
            json={"name": "Laptop", "description": "Pro 14", "price": "500.00", "stock": 4},
            headers=admin_headers,
        )
        p2_resp = client.post(
            "/products",
            json={"name": "Mouse", "price": "25.50", "stock": 3},
            headers=admin_headers,
        )
        assert p1_resp.status_code == 201
        assert p2_resp.status_code == 201
        p1, p2 = p1_resp.json(), p2_resp.json()

        # 4. Consulta de catálogo por ADMIN y CUSTOMER.
        assert len(client.get("/products", headers=admin_headers).json()) == 2
        assert client.get(f"/products/{p1['id']}", headers=cust1_headers).json()["stock"] == 4

        # 5. Creación de pedidos por ambos CUSTOMER.
        order1 = client.post("/orders", headers=cust1_headers).json()
        order2 = client.post("/orders", headers=cust2_headers).json()
        order1_id, order2_id = order1["id"], order2["id"]
        assert Decimal(order1["total"]) == Decimal("0.00")
        assert datetime.fromisoformat(order1["created_at"]).utcoffset() == timedelta(0)

        # 6-7. Incorporación con precios autoritativos, rechazo de manipulación y cálculo RN-06.
        assert (
            client.post(
                f"/orders/{order1_id}/items",
                json={"product_id": p1["id"], "quantity": 1, "unit_price": "1.00"},
                headers=cust1_headers,
            ).status_code
            == 422
        )
        assert (
            client.post(
                f"/orders/{order1_id}/items",
                json={"product_id": p1["id"], "quantity": 0},
                headers=cust1_headers,
            ).status_code
            == 400
        )

        add1 = client.post(
            f"/orders/{order1_id}/items",
            json={"product_id": p1["id"], "quantity": 2},
            headers=cust1_headers,
        )
        assert add1.status_code == 200
        assert Decimal(add1.json()["total"]) == Decimal("1000.00")

        # Cambio de precio posterior en catálogo no altera snapshot previo al incrementar línea.
        with database.begin() as conn:
            conn.execute(text("UPDATE products SET price = 700.00 WHERE id = :id"), {"id": UUID(p1["id"])})
        add1_inc = client.post(
            f"/orders/{order1_id}/items",
            json={"product_id": p1["id"], "quantity": 1},
            headers=cust1_headers,
        )
        assert add1_inc.status_code == 200
        assert Decimal(add1_inc.json()["total"]) == Decimal("1500.00")

        # Stock insuficiente acumulado (3 en pedido + 2 = 5 > 4) -> 422.
        assert (
            client.post(
                f"/orders/{order1_id}/items",
                json={"product_id": p1["id"], "quantity": 2},
                headers=cust1_headers,
            ).status_code
            == 422
        )

        add2 = client.post(
            f"/orders/{order1_id}/items",
            json={"product_id": p2["id"], "quantity": 2},
            headers=cust1_headers,
        )
        assert add2.status_code == 200
        assert Decimal(add2.json()["total"]) == Decimal("1551.00")

        # Stock intacto antes de confirmar.
        assert client.get(f"/products/{p1['id']}", headers=cust1_headers).json()["stock"] == 4
        assert client.get(f"/products/{p2['id']}", headers=cust1_headers).json()["stock"] == 3

        # 8. Confirmación y descuento real; segunda confirmación -> 409.
        confirmed = client.post(f"/orders/{order1_id}/confirm", headers=cust1_headers)
        assert confirmed.status_code == 200
        assert confirmed.json()["status"] == "CONFIRMED"
        assert Decimal(confirmed.json()["total"]) == Decimal("1551.00")
        assert client.post(f"/orders/{order1_id}/confirm", headers=cust1_headers).status_code == 409

        assert client.get(f"/products/{p1['id']}", headers=admin_headers).json()["stock"] == 1
        assert client.get(f"/products/{p2['id']}", headers=admin_headers).json()["stock"] == 1

        # 9-10. Consultas propias y globales ADMIN + rechazos de acceso ajeno y stock insuficiente.
        assert [o["id"] for o in client.get("/orders", headers=cust1_headers).json()] == [order1_id]
        assert len(client.get("/orders", headers=admin_headers).json()) == 2
        assert client.get(f"/orders/{order1_id}", headers=cust2_headers).status_code == 403
        assert client.post(
            f"/orders/{order2_id}/items",
            json={"product_id": p1["id"], "quantity": 1},
            headers=cust1_headers,
        ).status_code == 403
        assert client.post(f"/orders/{order2_id}/confirm", headers=cust1_headers).status_code == 403
        assert client.get(f"/orders/{order1_id}", headers=admin_headers).json()["status"] == "CONFIRMED"

        # Pedido 2 intenta pedir 2 unidades de p1 cuando solo queda 1 -> 422.
        assert (
            client.post(
                f"/orders/{order2_id}/items",
                json={"product_id": p1["id"], "quantity": 2},
                headers=cust2_headers,
            ).status_code
            == 422
        )

        # Matriz completa 401 sobre todas las rutas protegidas de Inventory y Orders.
        expired = PyJWTTokenService(
            integration_settings.jwt_secret_key_value,
            expire_minutes=5,
            clock=lambda: datetime.now(timezone.utc) - timedelta(minutes=10),
        ).create_access_token(cust1_id, Role.CUSTOMER)
        wrong_sig = PyJWTTokenService("other-jwt-secret-key-at-least-32b").create_access_token(
            cust1_id, Role.CUSTOMER
        )
        with database.begin() as conn:
            conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": ephemeral_id})
            conn.execute(text("UPDATE users SET is_active = false WHERE id = :id"), {"id": cust2_id})
            conn.execute(text("UPDATE users SET role = 'CUSTOMER' WHERE id = :id"), {"id": admin_id})

        invalid_headers_list = [
            {},
            {"Authorization": f"Basic {cust1_token}"},
            {"Authorization": "Bearer invalid.jwt.token"},
            {"Authorization": f"Bearer {expired}"},
            {"Authorization": f"Bearer {wrong_sig}"},
            {"Authorization": f"Bearer {ephemeral_token}"},
            cust2_headers,  # Cuenta inactiva
            admin_headers,  # Rol cambiado en BD
        ]
        protected_requests = [
            ("GET", "/products", None),
            ("GET", f"/products/{p1['id']}", None),
            ("POST", "/products", {"name": "Probe", "price": "5.00", "stock": 1}),
            ("GET", "/orders", None),
            ("GET", f"/orders/{order1_id}", None),
            ("POST", "/orders", None),
            ("POST", f"/orders/{order2_id}/items", {"product_id": p1["id"], "quantity": 1}),
            ("POST", f"/orders/{order2_id}/confirm", None),
        ]
        for bad_headers in invalid_headers_list:
            for method, path, body in protected_requests:
                resp = client.request(method, path, json=body, headers=bad_headers)
                assert resp.status_code == 401
                assert resp.headers["www-authenticate"] == "Bearer"
