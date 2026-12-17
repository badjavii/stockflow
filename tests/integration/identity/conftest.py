# ============================================================
"""
@file tests/integration/identity/conftest.py
@author Javier Otero
@brief Fixtures de PostgreSQL 17 aislado para pruebas de integración de Identity.

@details Exige configuración explícita mediante TEST_DATABASE_URL,
         TEST_DATABASE_ISOLATED=1 y TEST_DATABASE_MARKER; verifica la
         pertenencia de la instancia conectada mediante el marcador registrado
         en PostgreSQL antes de ejecutar migraciones, downgrades o TRUNCATE.

@see specs/identity/plan.md
@see specs/identity/tasks.md
"""
# ============================================================

from collections.abc import Iterator
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
import pytest
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.infrastructure.database import create_db_engine, create_session_factory
from tests.integration.identity.isolation import (
    resolve_authorized_test_database_url,
    verify_ephemeral_database_ownership,
)

## @brief Ruta absoluta del proyecto para localizar alembic.ini y .env local.
_PROJECT_ROOT = Path(__file__).resolve().parents[3]

## @brief Ruta absoluta del archivo alembic.ini en la raíz del proyecto.
_ALEMBIC_INI = _PROJECT_ROOT / "alembic.ini"


def _read_dotenv_database_url() -> str | None:
    """Lee DATABASE_URL de .env local si existe, únicamente como referencia de resguardo."""
    dotenv_path = _PROJECT_ROOT / ".env"
    if not dotenv_path.is_file():
        return None
    raw = dotenv_values(dotenv_path).get("DATABASE_URL")
    return str(raw) if raw else None


@pytest.fixture(scope="module")
def isolated_test_database_url() -> str:
    """
    @brief Valida y resuelve la URL aislada sin recurrir jamás a DATABASE_URL.

    @return URL PostgreSQL autorizada para pruebas temporales.
    """
    try:
        resolved = resolve_authorized_test_database_url(
            test_database_url=os.environ.get("TEST_DATABASE_URL"),
            isolated_flag=os.environ.get("TEST_DATABASE_ISOLATED"),
            test_marker=os.environ.get("TEST_DATABASE_MARKER"),
            dev_database_url=os.environ.get("DATABASE_URL"),
            dotenv_database_url=_read_dotenv_database_url(),
        )
    except ValueError as exc:
        pytest.fail(str(exc), pytrace=False)

    if resolved is None:
        pytest.skip(
            "Pruebas de integración omitidas: configure TEST_DATABASE_URL, "
            "TEST_DATABASE_ISOLATED=1 y TEST_DATABASE_MARKER."
        )
    return resolved


@pytest.fixture(scope="module")
def alembic_config(isolated_test_database_url: str) -> Config:
    """
    @brief Construye la configuración Alembic apuntando a la conexión aislada.

    @param isolated_test_database_url URL temporal verificada.
    @return Instancia Config de Alembic.
    """
    cfg = Config(str(_ALEMBIC_INI))
    cfg.set_main_option("sqlalchemy.url", isolated_test_database_url)
    return cfg


@pytest.fixture(scope="module")
def pg_engine(
    isolated_test_database_url: str,
    alembic_config: Config,
) -> Iterator[Engine]:
    """
    @brief Provee Engine conectado al PostgreSQL 17 temporal tras verificar su marcador.

    @param isolated_test_database_url URL temporal verificada.
    @param alembic_config Configuración Alembic ligada exactamente a la misma URL.
    @return Engine SQLAlchemy listo para las pruebas del módulo.
    """
    expected_marker = os.environ.get("TEST_DATABASE_MARKER", "")
    engine = create_db_engine(isolated_test_database_url)
    try:
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT current_database(), "
                    "pg_catalog.shobj_description(d.oid, 'pg_database') "
                    "FROM pg_database d WHERE d.datname = current_database()"
                )
            ).one()
            verify_ephemeral_database_ownership(
                current_database=str(row[0]),
                database_comment=row[1],
                expected_marker=expected_marker,
            )

        command.upgrade(alembic_config, "head")
        yield engine
    except ValueError as exc:
        pytest.fail(str(exc), pytrace=False)
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def pg_session_factory(pg_engine: Engine) -> sessionmaker[Session]:
    """
    @brief Factoría de sesiones SQLAlchemy ligada al PostgreSQL de pruebas.

    @param pg_engine Motor SQLAlchemy de integración.
    @return Factoría sessionmaker configurada.
    """
    return create_session_factory(pg_engine)


@pytest.fixture(autouse=True)
def clean_database(pg_engine: Engine) -> Iterator[None]:
    """
    @brief Limpia las tablas de negocio antes y después de cada prueba de integración.

    @param pg_engine Motor SQLAlchemy de integración.
    """
    with pg_engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE order_items, orders, users CASCADE"))
    yield
    with pg_engine.begin() as conn:
        conn.execute(text("TRUNCATE TABLE order_items, orders, users CASCADE"))
