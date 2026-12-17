# ============================================================
"""
@file tests/integration/inventory/conftest.py
@author Gustavo Morales, Javier Otero
@brief Aislamiento de pruebas de integración de Inventory con Identity real.
@details Cada escenario recibe un esquema PostgreSQL migrado independiente y
         autentica usuarios reales persistidos mediante POST /auth/token.
@see specs/inventory/RN-08/task.md
@see specs/integration/plan.md
"""
# ============================================================

from collections.abc import Callable, Iterator
import os
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.schema import CreateSchema, DropSchema

from app.identity.adapters.inbound.bootstrap_cli import run_bootstrap
from app.identity.adapters.inbound.dependencies import (
    get_session_factory,
    get_settings_dependency,
)
from app.infrastructure.config import Settings
from app.infrastructure.database import create_db_engine, create_session_factory
from app.main import create_app

## @brief Clave JWT sintética para pruebas integradas de Inventory/Orders.
INTEGRATION_JWT_SECRET = "inventory-integration-jwt-key-32!"

## @brief Credenciales sintéticas para el administrador inicial de pruebas.
INTEGRATION_ADMIN_EMAIL = "inventory.admin@example.com"
INTEGRATION_ADMIN_PASSWORD = "InventoryAdminPass!123"

## @brief Contraseña válida reutilizable para clientes registrados en pruebas.
INTEGRATION_CUSTOMER_PASSWORD = "InventoryCustomerPass!123"


def make_integration_settings(db_url: str, *, expire_minutes: int = 60) -> Settings:
    """@brief Construye Settings sintéticos apuntando al esquema PostgreSQL aislado."""
    return Settings(
        _env_file=None,
        DATABASE_URL=db_url,
        JWT_SECRET_KEY=INTEGRATION_JWT_SECRET,
        JWT_EXPIRE_MINUTES=expire_minutes,
        ADMIN_EMAIL=INTEGRATION_ADMIN_EMAIL,
        ADMIN_PASSWORD=INTEGRATION_ADMIN_PASSWORD,
    )


def build_integration_app(
    settings: Settings,
    session_factory: sessionmaker[Session] | None = None,
) -> FastAPI:
    """
    @brief Crea una instancia FastAPI aislada usando Identity real sin alterar verificadores.
    @param settings Configuración apuntando a la base/esquema temporal.
    @param session_factory Factoría opcional ligada al Engine de la fixture.
    @return Aplicación FastAPI lista para TestClient.
    """
    test_app = create_app()
    test_app.dependency_overrides[get_settings_dependency] = lambda: settings
    if session_factory is not None:
        test_app.dependency_overrides[get_session_factory] = lambda: session_factory
    return test_app


@pytest.fixture
def database() -> Iterator[Engine]:
    """@brief Migra un esquema aleatorio y elimina únicamente ese esquema."""
    url = os.getenv("INVENTORY_TEST_URL")
    if not url:
        pytest.skip("Requiere PostgreSQL de prueba")
    base = make_url(url)
    assert base.database == "inventory_test"
    schema = "inv_" + uuid4().hex
    admin = create_engine(base)
    scoped = base.update_query_dict({"options": f"-csearch_path={schema}"})
    scoped_url = scoped.render_as_string(hide_password=False)
    engine = create_db_engine(scoped_url)
    with admin.begin() as conn:
        conn.execute(CreateSchema(schema))
    try:
        config = Config("alembic.ini")
        config.set_main_option("sqlalchemy.url", scoped_url.replace("%", "%%"))
        command.upgrade(config, "head")
        yield engine
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))
        admin.dispose()


@pytest.fixture
def integration_settings(database: Engine) -> Settings:
    """@brief Provee Settings ligados al esquema aislado actual."""
    db_url = database.url.render_as_string(hide_password=False)
    return make_integration_settings(db_url)


@pytest.fixture
def session_factory(database: Engine) -> sessionmaker[Session]:
    """@brief Provee sessionmaker compartido sobre el esquema PostgreSQL de la prueba."""
    return create_session_factory(database)


@pytest.fixture
def api_app(
    integration_settings: Settings,
    session_factory: sessionmaker[Session],
) -> FastAPI:
    """@brief Aplicación FastAPI real con dependencias de Identity e infraestructura compartida."""
    return build_integration_app(integration_settings, session_factory=session_factory)


@pytest.fixture
def issued_tokens() -> dict[UUID, str]:
    """@brief Cachea tokens reales emitidos vía POST /auth/token por usuario de prueba."""
    return {}


@pytest.fixture
def issue_real_identity(
    database: Engine,
    integration_settings: Settings,
    session_factory: sessionmaker[Session],
    api_app: FastAPI,
    issued_tokens: dict[UUID, str],
) -> Callable[[str, str | None], tuple[UUID, str]]:
    """
    @brief Registra o inicializa un usuario real en users y emite su JWT vía POST /auth/token.
    @return Factoría (role, email_opcional) -> (user_id, access_token).
    """

    def _create_and_login(role: str, email: str | None = None) -> tuple[UUID, str]:
        with TestClient(api_app) as client:
            if role == "ADMIN":
                assert run_bootstrap(integration_settings, session_factory=session_factory) == 0
                token_resp = client.post(
                    "/auth/token",
                    data={
                        "username": INTEGRATION_ADMIN_EMAIL,
                        "password": INTEGRATION_ADMIN_PASSWORD,
                    },
                )
                assert token_resp.status_code == 200
                token = token_resp.json()["access_token"]
                with database.connect() as conn:
                    admin_id = conn.execute(
                        text("SELECT id FROM users WHERE email = :email"),
                        {"email": INTEGRATION_ADMIN_EMAIL},
                    ).scalar_one()
                issued_tokens[admin_id] = token
                return admin_id, token

            if role == "CUSTOMER":
                customer_email = email or f"customer.{uuid4().hex}@example.com"
                reg_resp = client.post(
                    "/auth/register",
                    json={"email": customer_email, "password": INTEGRATION_CUSTOMER_PASSWORD},
                )
                assert reg_resp.status_code == 201
                customer_id = UUID(reg_resp.json()["id"])
                token_resp = client.post(
                    "/auth/token",
                    data={
                        "username": customer_email,
                        "password": INTEGRATION_CUSTOMER_PASSWORD,
                    },
                )
                assert token_resp.status_code == 200
                token = token_resp.json()["access_token"]
                issued_tokens[customer_id] = token
                return customer_id, token

            raise ValueError(f"Perfil no soportado en fixture: {role}")

    return _create_and_login


@pytest.fixture
def draft_order(database: Engine) -> Callable[[UUID], UUID]:
    """@brief Inserta un pedido DRAFT en persistencia para un CUSTOMER real existente."""

    def _create(customer_id: UUID) -> UUID:
        order_id = uuid4()
        with database.begin() as conn:
            conn.execute(
                text("INSERT INTO orders(id, customer_id) VALUES (:id, :owner)"),
                {"id": order_id, "owner": customer_id},
            )
        return order_id

    return _create


@pytest.fixture
def catalog(
    integration_settings: Settings,
    session_factory: sessionmaker[Session],
    issue_real_identity: Callable[[str, str | None], tuple[UUID, str]],
    issued_tokens: dict[UUID, str],
):
    """
    @brief Provee TestClient con aplicación real y JWT emitidos mediante POST /auth/token.
    @details Conserva la firma catalog(role, actor=None) con usuarios reales en PostgreSQL
             y construye instancias aisladas aptas para hilos concurrentes.
    """

    def client(role: str, actor: UUID | None = None) -> TestClient:
        if actor is not None and actor in issued_tokens:
            token = issued_tokens[actor]
        else:
            _, token = issue_real_identity(role, None)
        app_instance = build_integration_app(
            integration_settings,
            session_factory=session_factory,
        )
        return TestClient(app_instance, headers={"Authorization": f"Bearer {token}"})

    return client


@pytest.fixture
def draft(
    issue_real_identity: Callable[[str, str | None], tuple[UUID, str]],
    draft_order: Callable[[UUID], UUID],
) -> tuple[UUID, UUID]:
    """@brief Crea un CUSTOMER real autenticado y un pedido DRAFT suyo en PostgreSQL."""
    owner_id, _ = issue_real_identity("CUSTOMER", None)
    order_id = draft_order(owner_id)
    return owner_id, order_id
