# ============================================================
"""
@file tests/integration/inventory/conftest.py
@author Gustavo Morales
@brief Aislamiento de pruebas de integración de Inventory.
@details Cada escenario recibe un esquema PostgreSQL migrado independiente.
@see specs/inventory/RN-08/task.md
"""
# ============================================================

import os
import secrets
from time import time
from types import SimpleNamespace
from uuid import UUID, uuid4

import jwt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.schema import CreateSchema, DropSchema

from app.main import app
from app.inventory.adapters.inbound.http import router


@pytest.fixture
def database():
    """@brief Migra un esquema aleatorio y elimina únicamente ese esquema."""
    url = os.getenv("INVENTORY_TEST_URL")
    if not url:
        pytest.skip("Requiere PostgreSQL de prueba")
    base = make_url(url)
    assert base.database == "inventory_test"
    schema = "inv_" + uuid4().hex
    admin = create_engine(base)
    scoped = base.update_query_dict({"options": f"-csearch_path={schema}"})
    engine = create_engine(scoped)
    with admin.begin() as conn:
        conn.execute(CreateSchema(schema))
    try:
        config = Config("alembic.ini")
        config.set_main_option("sqlalchemy.url", scoped.render_as_string(hide_password=False).replace("%", "%%"))
        command.upgrade(config, "head")
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))
        admin.dispose()


@pytest.fixture
def catalog(database, monkeypatch):
    """
    @brief Inyecta el verificador firmado exclusivamente en las pruebas.
    @details El cierre de cada cliente simula una nueva sesión de aplicación.
    """
    key = secrets.token_bytes(32)

    def verify(token):
        """@brief Rechaza tokens vencidos, incompletos o con firma inválida."""
        try:
            claims = jwt.decode(token, key, algorithms=["HS256"],
                                options={"require": ["exp", "iat", "sub", "role"]})
            return SimpleNamespace(user_id=UUID(claims["sub"]), role=claims["role"])
        except (jwt.InvalidTokenError, ValueError):
            return None

    def client(role, actor, expires=4102444800):
        """@brief Crea un cliente con token de prueba firmado."""
        issued = min(int(time()), expires - 1)
        claims = {"sub": str(actor), "role": role, "iat": issued, "exp": expires}
        token = jwt.encode(claims, key, algorithm="HS256")
        return TestClient(app, headers={"Authorization": f"Bearer {token}"})

    monkeypatch.setattr(router, "get_engine", lambda: database)
    monkeypatch.setitem(app.dependency_overrides, router.get_verifier, lambda: verify)
    return client


@pytest.fixture
def draft(database):
    """@brief Crea un pedido vacío cuyo propietario puede agregar productos."""
    owner, order = uuid4(), uuid4()
    with database.begin() as conn:
        conn.execute(
            text("INSERT INTO users(id,email,hashed_password) VALUES (:id,'buyer@example.invalid','unused')"),
            {"id": owner},
        )
        conn.execute(
            text("INSERT INTO orders(id,customer_id) VALUES (:id,:owner)"),
            {"id": order, "owner": owner},
        )
    return owner, order
