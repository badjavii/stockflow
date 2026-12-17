# ============================================================
"""
@file tests/integration/inventory/test_products.py
@author Gustavo Morales, Javier Otero
@brief Integración del catálogo con Identity real, JWT y PostgreSQL 17.
@details Verifica permisos, vigencia en BD, infraestructura compartida y persistencia.
@see specs/inventory/RN-08/task.md
@see specs/integration/plan.md
"""
# ============================================================

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import jwt
from sqlalchemy import text

from app.identity.adapters.inbound.dependencies import (
    get_db_session,
    get_session_factory,
    get_settings_dependency,
)
from app.identity.adapters.outbound.jwt_token_service import PyJWTTokenService
from app.identity.domain.models import Role
from app.main import create_app
from tests.integration.inventory.conftest import build_integration_app


def test_signed_catalog(database, catalog, issue_real_identity, integration_settings, caplog):
    """@brief Verifica permisos reales vía POST /auth/token y visibilidad tras renovar conexiones."""
    body = {"name": "Caja", "price": "2.50", "stock": 9}
    admin_id, admin_token = issue_real_identity("ADMIN", None)
    customer_id, customer_token = issue_real_identity("CUSTOMER", None)

    with catalog("ADMIN", admin_id) as client:
        created = client.post("/products", json=body)
        assert created.status_code == 201
        assert admin_token not in created.text
        product = created.json()
        assert product["stock"] == 9
    with catalog("CUSTOMER", customer_id) as client:
        assert client.post("/products", json={**body, "role": "ADMIN"}).status_code == 403

    expired_token = PyJWTTokenService(
        integration_settings.jwt_secret_key_value,
        expire_minutes=5,
        clock=lambda: datetime.now(timezone.utc) - timedelta(minutes=10),
    ).create_access_token(admin_id, Role.ADMIN)

    with TestClient(build_integration_app(integration_settings)) as client:
        for headers in (
            {},
            {"Authorization": f"Bearer {expired_token}"},
            {"Authorization": "Bearer invalid"},
        ):
            resp = client.get("/products", headers=headers)
            assert resp.status_code == 401
            assert resp.headers["www-authenticate"] == "Bearer"
        expired_post = client.post(
            "/products",
            json=body,
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert expired_post.status_code == 401
        assert expired_post.headers["www-authenticate"] == "Bearer"

    database.dispose()
    for role, actor_id in (("ADMIN", admin_id), ("CUSTOMER", customer_id)):
        with catalog(role, actor_id) as client:
            assert client.get("/products").json() == [product]
            assert client.get(f"/products/{product['id']}").json() == product
    assert admin_token not in caplog.text
    assert customer_token not in caplog.text
    assert expired_token not in caplog.text


def test_catalog_token_contract(database, catalog, issue_real_identity, integration_settings, caplog):
    """
    @brief Verifica el formato de JWT emitido por POST /auth/token y rechazo de firma/esquema.
    """
    admin_id, token = issue_real_identity("ADMIN", None)
    claims = jwt.decode(token, options={"verify_signature": False})
    assert {"sub", "role", "iat", "exp"} <= claims.keys()
    assert UUID(claims["sub"]) == admin_id
    assert claims["role"] == "ADMIN"
    assert claims["iat"] < claims["exp"]

    header, payload, signature = token.split(".")
    changed = ("A" if signature[0] != "A" else "B") + signature[1:]
    tampered = f"{header}.{payload}.{changed}"

    with catalog("ADMIN", admin_id) as client:
        for authorization in (f"Bearer {tampered}", f"Basic {token}"):
            client.headers["Authorization"] = authorization
            responses = [
                client.get("/products"),
                client.get(f"/products/{uuid4()}"),
                client.post("/products", json={"name": "Caja", "price": "2.50", "stock": 0}),
            ]
            for response in responses:
                assert response.status_code == 401
                assert response.headers["www-authenticate"] == "Bearer"
                assert token not in response.text
                assert tampered not in response.text
    assert token not in caplog.text
    assert tampered not in caplog.text
    with database.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM products")) == 0


def test_catalog_rejects_deleted_inactive_and_role_changed_users(
    database,
    api_app,
    issue_real_identity,
):
    """@brief Rechaza 401 en catálogo cuando el usuario fue eliminado, desactivado o cambió de rol."""
    admin_id, admin_token = issue_real_identity("ADMIN", None)
    cust_id, cust_token = issue_real_identity("CUSTOMER", None)
    deleted_id, deleted_token = issue_real_identity("CUSTOMER", None)

    with TestClient(api_app) as client:
        product_resp = client.post(
            "/products",
            json={"name": "Teclado", "price": "19.99", "stock": 4},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert product_resp.status_code == 201
        product_id = product_resp.json()["id"]

        # Cuenta eliminada sin referencias FK -> 401
        assert (
            client.get("/products", headers={"Authorization": f"Bearer {deleted_token}"}).status_code
            == 200
        )
        with database.begin() as conn:
            conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": deleted_id})
        for path in ("/products", f"/products/{product_id}"):
            resp = client.get(path, headers={"Authorization": f"Bearer {deleted_token}"})
            assert resp.status_code == 401
            assert resp.headers["www-authenticate"] == "Bearer"

        # Cuenta desactivada is_active=False -> 401
        with database.begin() as conn:
            conn.execute(text("UPDATE users SET is_active = false WHERE id = :id"), {"id": cust_id})
        inactive_resp = client.get("/products", headers={"Authorization": f"Bearer {cust_token}"})
        assert inactive_resp.status_code == 401
        assert inactive_resp.headers["www-authenticate"] == "Bearer"

        # Cambio de rol en BD (ADMIN degradado a CUSTOMER y CUSTOMER promovido a único ADMIN) -> 401
        with database.begin() as conn:
            conn.execute(text("UPDATE users SET is_active = true WHERE id = :id"), {"id": cust_id})
            conn.execute(text("UPDATE users SET role = 'CUSTOMER' WHERE id = :id"), {"id": admin_id})
            conn.execute(text("UPDATE users SET role = 'ADMIN' WHERE id = :id"), {"id": cust_id})

        demoted_post = client.post(
            "/products",
            json={"name": "Mouse", "price": "9.50", "stock": 2},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert demoted_post.status_code == 401
        assert demoted_post.headers["www-authenticate"] == "Bearer"

        promoted_get = client.get("/products", headers={"Authorization": f"Bearer {cust_token}"})
        assert promoted_get.status_code == 401
        assert promoted_get.headers["www-authenticate"] == "Bearer"


def test_shared_engine_lifecycle_and_session_isolation_across_modules(
    database,
    integration_settings,
    issue_real_identity,
    draft_order,
    monkeypatch,
):
    """
    @brief Verifica Engine/session_factory único en app.state, sesiones aisladas y dispose() al cierre.
    """
    real_app = create_app()
    real_app.dependency_overrides[get_settings_dependency] = lambda: integration_settings

    # Inicializa ADMIN y CUSTOMER antes de inspeccionar sesiones sin override de get_session_factory.
    admin_id, admin_token = issue_real_identity("ADMIN", None)
    cust_id, cust_token = issue_real_identity("CUSTOMER", None)
    order_id = draft_order(cust_id)

    created_sessions: list[object] = []
    disposed_engines: list[object] = []

    with TestClient(real_app) as client:
        # Fuerza uso de app.state.session_factory desde POST /products y captura el Engine propio.
        prod_resp = client.post(
            "/products",
            json={"name": "Monitor", "price": "120.00", "stock": 5},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert prod_resp.status_code == 201
        product_id = prod_resp.json()["id"]

        shared_engine = real_app.state.db_engine
        shared_factory = real_app.state.session_factory
        assert shared_engine.hide_parameters is True

        orig_dispose = shared_engine.dispose

        def tracked_dispose() -> None:
            disposed_engines.append(shared_engine)
            orig_dispose()

        monkeypatch.setattr(shared_engine, "dispose", tracked_dispose)

        class _InstrumentedFactory:
            def __init__(self, inner):
                self._inner = inner

            def __call__(self, *args, **kwargs):
                session = self._inner(*args, **kwargs)
                created_sessions.append(session)
                return session

        real_app.dependency_overrides[get_session_factory] = lambda: _InstrumentedFactory(
            shared_factory
        )
        # Re-verifica Identity (/products), Orders items (/items y /confirm) sobre el mismo Engine.
        assert client.get("/products", headers={"Authorization": f"Bearer {cust_token}"}).status_code == 200
        assert real_app.state.db_engine is shared_engine
        assert real_app.state.session_factory is shared_factory

        item_resp = client.post(
            f"/orders/{order_id}/items",
            json={"product_id": product_id, "quantity": 2},
            headers={"Authorization": f"Bearer {cust_token}"},
        )
        assert item_resp.status_code == 200
        confirm_resp = client.post(
            f"/orders/{order_id}/confirm",
            headers={"Authorization": f"Bearer {cust_token}"},
        )
        assert confirm_resp.status_code == 200

        assert real_app.state.db_engine is shared_engine
        # Conserva referencias vivas a todas las Session para impedir reutilización de id().
        assert len(created_sessions) >= 6
        assert len({id(session) for session in created_sessions}) == len(created_sessions)
        assert disposed_engines == []

    # Al cerrar TestClient (_lifespan), dispose() fue invocado sobre el Engine administrado.
    assert disposed_engines == [shared_engine]
    assert admin_id != cust_id
