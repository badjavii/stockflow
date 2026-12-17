# ============================================================
"""
@file tests/integration/inventory/test_confirmation.py
@author Gustavo Morales, Javier Otero
@brief Verifica el contrato HTTP de confirmación en PostgreSQL con Identity real.
@details Cada comprobación del estado persistido usa una sesión independiente.
@see specs/inventory/RF-06/task.md
@see specs/integration/plan.md
"""
# ============================================================

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.identity.adapters.inbound.error_handlers import SanitizedServerError
from app.identity.adapters.outbound.jwt_token_service import PyJWTTokenService
from app.identity.domain.models import Role
from app.orders.adapters.outbound.persistence.repository import SqlAlchemyOrderRepository


@pytest.fixture
def purchase(draft, catalog, issue_real_identity):
    """@brief Incorpora dos productos con precios e impuestos conocidos."""
    owner, order = draft
    admin_id, _ = issue_real_identity("ADMIN", None)
    products = []
    with catalog("ADMIN", admin_id) as admin, catalog("CUSTOMER", owner) as buyer:
        for name, stock in (("Caja", 2), ("Lápiz", 5)):
            product = admin.post("/products", json={
                "name": name, "stock": stock, "price": "2.50",
            }).json()
            products.append(product["id"])
            result = buyer.post(f"/orders/{order}/items", json={
                "product_id": product["id"], "quantity": 2,
            })
            assert result.status_code == 200
    return products


def snapshot(database, order):
    """@brief Recupera estado, total calculado y saldos en una sesión nueva."""
    with Session(database) as session:
        saved = SqlAlchemyOrderRepository(session).get_by_id(order)
        stock = dict(session.execute(text("SELECT name,stock FROM products")).all())
        return saved.status.value, saved.calculate_total(), stock


def test_confirm_once(database, draft, purchase, catalog):
    """@brief Verifica el descuento exacto y la unicidad de la confirmación."""
    owner, order = draft
    url = f"/orders/{order}/confirm"
    with database.begin() as conn:
        conn.execute(text("UPDATE products SET price = 99"))
    with catalog("CUSTOMER", owner) as client:
        response = client.post(url)
        assert response.status_code == 200
        assert response.json()["status"] == "CONFIRMED"
        expected = ("CONFIRMED", Decimal("10.00"), {"Caja": 0, "Lápiz": 3})
        assert Decimal(response.json()["total"]) == Decimal("10.00")
        assert snapshot(database, order) == expected
        assert client.post(url).status_code == 409
        assert snapshot(database, order) == expected


def test_rejections(
    database,
    draft,
    catalog,
    api_app,
    integration_settings,
    issue_real_identity,
):
    """@brief Distingue autenticación real, vigencia en BD, propiedad, ruta y contenido."""
    owner, order = draft
    admin_id, _ = issue_real_identity("ADMIN", None)
    other_id, _ = issue_real_identity("CUSTOMER", None)
    deleted_id, deleted_token = issue_real_identity("CUSTOMER", None)
    url = f"/orders/{order}/confirm"

    expired_token = PyJWTTokenService(
        integration_settings.jwt_secret_key_value,
        expire_minutes=5,
        clock=lambda: datetime.now(timezone.utc) - timedelta(minutes=10),
    ).create_access_token(owner, Role.CUSTOMER)

    with database.begin() as conn:
        conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": deleted_id})

    with TestClient(api_app) as client:
        for headers in (
            {},
            {"Authorization": "Bearer invalid"},
            {"Authorization": f"Bearer {expired_token}"},
            {"Authorization": f"Bearer {deleted_token}"},
        ):
            resp = client.post(url, headers=headers)
            assert resp.status_code == 401
            assert resp.headers["www-authenticate"] == "Bearer"

    with catalog("ADMIN", admin_id) as client:
        assert client.post(url).status_code == 403
    with catalog("CUSTOMER", other_id) as client:
        assert client.post(url).status_code == 403
    with catalog("CUSTOMER", owner) as client:
        assert client.post("/orders/invalid/confirm").status_code == 422
        assert client.post(f"/orders/{uuid4()}/confirm").status_code == 404
        assert client.post(url).status_code == 400
    assert snapshot(database, order) == ("DRAFT", Decimal("0"), {})


def test_unavailable_product_and_fk_integrity(
    database,
    draft,
    purchase,
    catalog,
    api_app,
    integration_settings,
    session_factory,
):
    """
    @brief Rechaza stock insuficiente o producto ausente con rollback y protege la FK de productos.
    """
    owner, order = draft
    from sqlalchemy.exc import IntegrityError
    from app.orders.adapters.inbound.http import items as orders_di
    from app.orders.adapters.outbound.persistence.repository import LockedOrderRepository
    from app.orders.application.use_cases import ConfirmOrderUseCase
    from app.orders.domain.exceptions import ProductNotFoundError
    from tests.integration.inventory.conftest import build_integration_app

    # 1) La FK order_items.product_id -> products.id impide borrar un producto referenciado.
    with pytest.raises(IntegrityError) as fk_error, database.begin() as conn:
        conn.execute(text("DELETE FROM products WHERE id = :id"), {"id": purchase[1]})
    assert fk_error.value.orig.sqlstate == "23503"

    # 2) Stock insuficiente durante confirmación -> 422 y rollback completo.
    with database.begin() as conn:
        conn.execute(text("UPDATE products SET stock = 1 WHERE id = :id"), {"id": purchase[1]})
    before = snapshot(database, order)
    with catalog("CUSTOMER", owner) as client:
        response = client.post(f"/orders/{order}/confirm")
        assert response.status_code == 422
    assert snapshot(database, order) == before

    # 3) Producto inexistente en incorporación -> 422 Product unavailable sin cambios parciales.
    with catalog("CUSTOMER", owner) as client:
        missing_item_resp = client.post(
            f"/orders/{order}/items",
            json={"product_id": str(uuid4()), "quantity": 1},
        )
        assert missing_item_resp.status_code == 422
        assert missing_item_resp.json()["detail"] == "Product unavailable"
    assert snapshot(database, order) == before

    # 4) Ante ProductNotFoundError durante confirmación, revierte cualquier descuento previo.
    class _FailingMissingProductPort:
        def get_unit_price(self, product_id):
            raise ProductNotFoundError(product_id)

        def check_availability(self, product_id, quantity):
            return False

        def reserve(self, product_id, quantity):
            pass

        def release(self, product_id, quantity):
            pass

        def deduct_stock(self, items):
            raise ProductNotFoundError(items[-1][0])

    failing_app = build_integration_app(integration_settings, session_factory=session_factory)

    def _override_confirm():
        with Session(database) as session, session.begin():
            yield ConfirmOrderUseCase(LockedOrderRepository(session), _FailingMissingProductPort())

    failing_app.dependency_overrides[orders_di.confirmation_use_case] = _override_confirm
    with catalog("CUSTOMER", owner) as signed, TestClient(
        failing_app, headers=signed.headers
    ) as client:
        missing_confirm = client.post(f"/orders/{order}/confirm")
        assert missing_confirm.status_code == 422
        assert missing_confirm.json()["detail"] == "Product unavailable"
    assert snapshot(database, order) == before


def test_commit_failure(database, draft, purchase, catalog, api_app):
    """
    @brief Fuerza un fallo después de descontar y guardar.
    @details La restricción diferida solo falla al confirmar la transacción.
    """
    owner, order = draft
    with database.begin() as conn:
        conn.execute(text("CREATE TABLE allowed_status (status varchar(20) PRIMARY KEY)"))
        conn.execute(text("INSERT INTO allowed_status VALUES ('DRAFT')"))
        conn.execute(text(
            "ALTER TABLE orders ADD FOREIGN KEY (status) REFERENCES allowed_status(status) "
            "DEFERRABLE INITIALLY DEFERRED"
        ))
    before = snapshot(database, order)
    with catalog("CUSTOMER", owner) as signed, TestClient(
        api_app, raise_server_exceptions=False, headers=signed.headers
    ) as client:
        response = client.post(f"/orders/{order}/confirm")
        assert response.status_code == 500
        assert response.json() == {"detail": "Error interno del servidor."}
        assert "allowed_status" not in response.text
        assert "23503" not in response.text
    assert snapshot(database, order) == before
    with catalog("CUSTOMER", owner) as client, pytest.raises(SanitizedServerError) as failure:
        client.post(f"/orders/{order}/confirm")
    assert "IntegrityError" in str(failure.value)
    assert failure.value.__cause__ is None
    assert snapshot(database, order) == before


@pytest.mark.parametrize("units,expected", [(4, 200), (3, 422)])
def test_repeated_lines(database, draft, purchase, catalog, units, expected):
    """
    @brief Confirma según la suma de líneas de un mismo producto.
    @details Inserta la segunda línea directamente porque el alta ordinaria las fusiona.
    """
    owner, order = draft
    with database.begin() as conn:
        conn.execute(text("UPDATE products SET stock=:units WHERE id=:id"),
                     {"units": units, "id": purchase[0]})
        conn.execute(text(
            "INSERT INTO order_items (id, order_id, product_id, unit_price, tax_rate, quantity) "
            "VALUES (:id, :order, :product, 2.50, 0.10, 2)"
        ), {"id": uuid4(), "order": order, "product": purchase[0]})
    before = snapshot(database, order)
    with catalog("CUSTOMER", owner) as client:
        assert client.post(f"/orders/{order}/confirm").status_code == expected
    after = snapshot(database, order)
    if expected == 200:
        assert after == ("CONFIRMED", Decimal("15.00"), {"Caja": 0, "Lápiz": 3})
    else:
        assert after == before
