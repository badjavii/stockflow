# ============================================================
"""
@file tests/integration/inventory/test_confirmation.py
@author Gustavo Morales
@brief Verifica el contrato HTTP de confirmación en PostgreSQL.
@details Cada comprobación del estado persistido usa una sesión independiente.
@see specs/inventory/RF-06/task.md
"""
# ============================================================

from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.identity.adapters.inbound.error_handlers import SanitizedServerError
from app.main import app
from app.orders.adapters.outbound.persistence.repository import SqlAlchemyOrderRepository


@pytest.fixture
def purchase(draft, catalog):
    """@brief Incorpora dos productos con precios e impuestos conocidos."""
    owner, order = draft
    products = []
    with catalog("ADMIN", uuid4()) as admin, catalog("CUSTOMER", owner) as buyer:
        for name, stock in (("Caja", 2), ("Lápiz", 5)):
            product = admin.post("/products", json={
                "name": name, "stock": stock, "price": "2.50",
            }).json()
            products.append(product["id"])
            result = buyer.post(f"/orders/{order}/items", json={
                "product_id": product["id"], "quantity": 2,
                "unit_price": "2.50", "tax_rate": "0.10",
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
        expected = ("CONFIRMED", Decimal("11.00"), {"Caja": 0, "Lápiz": 3})
        assert snapshot(database, order) == expected
        assert client.post(url).status_code == 409
        assert snapshot(database, order) == expected


def test_rejections(database, draft, catalog):
    """@brief Distingue errores de autenticación, propiedad, ruta y contenido."""
    owner, order = draft
    url = f"/orders/{order}/confirm"
    with TestClient(app) as client:
        assert client.post(url).status_code == 401
        assert client.post(url, headers={"Authorization": "Bearer invalid"}).status_code == 401
    with catalog("ADMIN", owner) as client:
        assert client.post(url).status_code == 403
    with catalog("CUSTOMER", uuid4()) as client:
        assert client.post(url).status_code == 403
    with catalog("CUSTOMER", owner) as client:
        assert client.post("/orders/invalid/confirm").status_code == 422
        assert client.post(f"/orders/{uuid4()}/confirm").status_code == 404
        assert client.post(url).status_code == 400
    assert snapshot(database, order) == ("DRAFT", Decimal("0"), {})


@pytest.mark.parametrize("missing", [False, True])
def test_unavailable_product(database, draft, purchase, catalog, missing):
    """@brief Rechaza el lote completo si un producto falta o resulta insuficiente."""
    owner, order = draft
    with database.begin() as conn:
        statement = "DELETE FROM products" if missing else "UPDATE products SET stock = 1"
        conn.execute(text(statement + " WHERE id = :id"), {"id": purchase[1]})
    before = snapshot(database, order)
    with catalog("CUSTOMER", owner) as client:
        response = client.post(f"/orders/{order}/confirm")
        assert response.status_code == 422
        if missing:
            assert response.json()["detail"] == "Product unavailable"
    assert snapshot(database, order) == before


def test_commit_failure(database, draft, purchase, catalog):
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
        app, raise_server_exceptions=False, headers=signed.headers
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
        assert after == ("CONFIRMED", Decimal("16.50"), {"Caja": 0, "Lápiz": 3})
    else:
        assert after == before
