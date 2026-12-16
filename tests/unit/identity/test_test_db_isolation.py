# ============================================================
"""
@file tests/unit/identity/test_test_db_isolation.py
@author Javier Otero
@brief Pruebas de aislamiento de base de pruebas PostgreSQL y configuración Alembic (T-ID-02).

@see specs/identity/tasks.md
"""
# ============================================================

from configparser import ConfigParser
import os
from pathlib import Path

from alembic.config import Config
import pytest

from tests.integration.identity.isolation import (
    format_ephemeral_database_comment,
    resolve_authorized_test_database_url,
    verify_ephemeral_database_ownership,
)


# ============================================================
# Constantes sintéticas para pruebas de aislamiento
# ============================================================

## @brief Ruta raíz del proyecto.
PROJECT_ROOT = Path(__file__).resolve().parents[3]


# ============================================================
# Pruebas de protección de base de desarrollo y precedencia Alembic
# ============================================================


def test_alembic_ini_has_single_empty_sqlalchemy_url() -> None:
    """Verifica que alembic.ini tenga una única sqlalchemy.url vacía sin credenciales."""
    ini_path = PROJECT_ROOT / "alembic.ini"
    lines = [
        line.strip()
        for line in ini_path.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith("sqlalchemy.url")
    ]
    assert len(lines) == 1
    assert lines[0] in ("sqlalchemy.url =", "sqlalchemy.url=")

    parser = ConfigParser()
    parser.read(ini_path, encoding="utf-8")
    assert parser.get("alembic", "sqlalchemy.url") == ""


def test_missing_or_unauthorized_test_db_returns_none_without_falling_back_to_database_url() -> None:
    """No usa DATABASE_URL como respaldo si falta TEST_DATABASE_URL o TEST_DATABASE_ISOLATED."""
    dev_url = "postgresql+psycopg://stockflow:devpass@localhost:5432/stockflow"

    assert (
        resolve_authorized_test_database_url(
            test_database_url=None,
            isolated_flag="1",
            test_marker="marker-123",
            dev_database_url=dev_url,
        )
        is None
    )
    assert (
        resolve_authorized_test_database_url(
            test_database_url="",
            isolated_flag="1",
            test_marker="marker-123",
            dev_database_url=dev_url,
        )
        is None
    )
    assert (
        resolve_authorized_test_database_url(
            test_database_url="postgresql+psycopg://testuser:testpass@127.0.0.1:55432/stockflow_test",
            isolated_flag=None,
            test_marker="marker-123",
            dev_database_url=dev_url,
        )
        is None
    )
    assert (
        resolve_authorized_test_database_url(
            test_database_url="postgresql+psycopg://testuser:testpass@127.0.0.1:55432/stockflow_test",
            isolated_flag="1",
            test_marker=None,
            dev_database_url=dev_url,
        )
        is None
    )


@pytest.mark.parametrize(
    "unsafe_test_url",
    [
        "postgresql+psycopg://stockflow:devpass@localhost:5432/stockflow",
        "postgresql://otheruser:otherpass@127.0.0.1:5432/stockflow",
        "postgresql+psycopg://testuser:testpass@db:5432/stockflow_test",
        "postgresql+psycopg://testuser:testpass@127.0.0.1:55432/stockflow",
        "postgresql+psycopg://testuser:testpass@127.0.0.1:55432/postgres",
        "postgresql+psycopg://otheruser:otherpass@127.0.0.1:5432/dev_custom",
    ],
)
def test_rejects_test_database_url_targeting_dev_or_shared_databases(
    unsafe_test_url: str,
) -> None:
    """Rechaza conexiones hacia la base de desarrollo o sin garantías múltiples de aislamiento."""
    dev_url = "postgresql+psycopg://stockflow:devpass@127.0.0.1:5432/dev_custom"

    with pytest.raises(ValueError):
        resolve_authorized_test_database_url(
            test_database_url=unsafe_test_url,
            isolated_flag="1",
            test_marker="marker-123",
            dev_database_url=dev_url,
        )


def test_accepts_isolated_test_database_url_distinct_from_dev() -> None:
    """Acepta una base temporal autorizada y distinta de desarrollo."""
    dev_url = "postgresql+psycopg://stockflow:devpass@127.0.0.1:5432/stockflow"
    test_url = "postgresql+psycopg://stockflow_test:test_pass_only@127.0.0.1:55432/stockflow_test"

    resolved = resolve_authorized_test_database_url(
        test_database_url=test_url,
        isolated_flag="1",
        test_marker="marker-123",
        dev_database_url=dev_url,
    )
    assert resolved == test_url


def test_verify_ephemeral_database_ownership_requires_matching_marker() -> None:
    """Rechaza bases externas sin el marcador único del entorno temporal."""
    verify_ephemeral_database_ownership(
        current_database="stockflow_test",
        database_comment=format_ephemeral_database_comment("run-abc-123"),
        expected_marker="run-abc-123",
    )

    with pytest.raises(ValueError):
        verify_ephemeral_database_ownership(
            current_database="stockflow_test",
            database_comment=None,
            expected_marker="run-abc-123",
        )

    with pytest.raises(ValueError):
        verify_ephemeral_database_ownership(
            current_database="stockflow_test",
            database_comment=format_ephemeral_database_comment("other-run"),
            expected_marker="run-abc-123",
        )


def test_alembic_config_url_takes_precedence_over_database_url_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Garantiza que Alembic use el sqlalchemy.url explícito aunque DATABASE_URL exista en entorno."""
    from app.infrastructure.database import resolve_alembic_database_url

    dev_url = "postgresql+psycopg://stockflow:devpass@127.0.0.1:5432/stockflow"
    isolated_url = "postgresql://stockflow_test:test_pass_only@127.0.0.1:55432/stockflow_test"
    monkeypatch.setenv("DATABASE_URL", dev_url)
    for secret_var in ("JWT_SECRET_KEY", "ADMIN_EMAIL", "ADMIN_PASSWORD"):
        monkeypatch.delenv(secret_var, raising=False)

    assert resolve_alembic_database_url(isolated_url, _env_file=None) == (
        "postgresql+psycopg://stockflow_test:test_pass_only@127.0.0.1:55432/stockflow_test"
    )
    assert resolve_alembic_database_url("", _env_file=None) == dev_url
    assert os.environ["DATABASE_URL"] == dev_url
