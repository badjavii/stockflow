# ============================================================
"""
@file tests/integration/inventory/test_products.py
@author Gustavo Morales
@brief Integración del catálogo con JWT firmado en pruebas.
@details Verifica permisos y persistencia sin reemplazar Identity en producción.
@see specs/inventory/RN-08/task.md
"""
# ============================================================

from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def test_signed_catalog(database, catalog, caplog):
    """@brief Verifica la visibilidad del catálogo tras renovar las conexiones."""
    body = {"name": "Caja", "price": "2.50", "stock": 9}
    with catalog("ADMIN", uuid4()) as client:
        secret = client.headers["Authorization"].split()[1]
        created = client.post("/products", json=body)
        assert created.status_code == 201
        assert secret not in created.text
        product = created.json()
        assert product["stock"] == 9
    with catalog("CUSTOMER", uuid4()) as client:
        assert client.post("/products", json={**body, "role": "ADMIN"}).status_code == 403
    with catalog("ADMIN", uuid4(), expires=1) as client:
        assert client.post("/products", json=body).status_code == 401
    with TestClient(app) as client:
        assert client.get("/products", headers={"Authorization": "Bearer invalid"}).status_code == 401
    database.dispose()
    for role in ("ADMIN", "CUSTOMER"):
        with catalog(role, uuid4()) as client:
            assert client.get("/products").json() == [product]
            assert client.get(f"/products/{product['id']}").json() == product
    assert secret not in caplog.text
