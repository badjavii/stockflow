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


def test_catalog_token_contract(database, catalog, caplog):
    """
    @brief Verifica el formato de los JWT de prueba y el rechazo de credenciales.
    @details La lectura sin firma solo inspecciona los campos del token de prueba.
    """
    import jwt
    from sqlalchemy import text

    with catalog("ADMIN", uuid4()) as client:
        token = client.headers["Authorization"].split()[1]
        claims = jwt.decode(token, options={"verify_signature": False})
        assert {"sub", "role", "iat", "exp"} <= claims.keys()
        assert claims["iat"] < claims["exp"]
        header, payload, signature = token.split(".")
        changed = ("A" if signature[0] != "A" else "B") + signature[1:]
        tampered = f"{header}.{payload}.{changed}"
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
