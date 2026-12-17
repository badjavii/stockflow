# ============================================================
"""
@file tests/unit/identity/test_config.py
@author Javier Otero
@brief Pruebas unitarias de configuración centralizada e infraestructura lazy (T-ID-02).

@see specs/identity/plan.md
@see specs/identity/tasks.md
"""
# ============================================================

import os
from pathlib import Path
import subprocess
import sys

from pydantic import ValidationError
import pytest

from app.infrastructure.config import DatabaseSettings, Settings, get_database_settings, get_settings
from app.infrastructure.database import create_db_engine


# ============================================================
# Constantes sintéticas para pruebas de configuración
# ============================================================

## @brief URL PostgreSQL sintética para pruebas unitarias sin conexión real.
SYNTHETIC_DB_URL = "postgresql+psycopg://testuser:TopSecretDbPass123!@localhost:5432/testdb"

## @brief Clave sintética de exactamente 32 bytes para pruebas de configuración JWT.
SYNTHETIC_JWT_KEY_32 = "synthetic-test-jwt-secret-32byte"

## @brief Contraseña administrativa sintética para pruebas de ocultación de secretos.
SYNTHETIC_ADMIN_PASS = "SyntheticAdminPass123!"

## @brief Ruta raíz del proyecto para ejecutar importaciones en subproceso limpio.
PROJECT_ROOT = Path(__file__).resolve().parents[3]


# ============================================================
# Pruebas de validación, subproceso aislado y protección de secretos
# ============================================================


def test_importing_infrastructure_modules_in_clean_subprocess_requires_no_env(
    tmp_path: Path,
) -> None:
    """Verifica en subproceso independiente que importar infraestructura no exige entorno ni .env."""
    clean_env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": str(PROJECT_ROOT),
    }
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import app.infrastructure.config; import app.infrastructure.database",
        ],
        cwd=tmp_path,
        env=clean_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_database_settings_loads_without_jwt_or_admin_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Permite cargar configuración de BD (Alembic) sin exigir JWT_SECRET_KEY ni ADMIN_*."""
    for var in ("JWT_SECRET_KEY", "ADMIN_EMAIL", "ADMIN_PASSWORD"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("DATABASE_URL", SYNTHETIC_DB_URL)

    db_settings = get_database_settings(_env_file=None)
    assert isinstance(db_settings, DatabaseSettings)
    assert db_settings.database_url_value == SYNTHETIC_DB_URL
    assert "TopSecretDbPass123!" not in repr(db_settings)


def test_settings_loads_valid_configuration_with_default_ttl() -> None:
    """Valida carga correcta con algoritmo HS256, clave >= 32 bytes y TTL 60 min."""
    settings = Settings(
        _env_file=None,
        DATABASE_URL=SYNTHETIC_DB_URL,
        JWT_SECRET_KEY=SYNTHETIC_JWT_KEY_32,
        ADMIN_EMAIL="admin@example.com",
        ADMIN_PASSWORD=SYNTHETIC_ADMIN_PASS,
    )

    assert settings.database_url_value == SYNTHETIC_DB_URL
    assert settings.jwt_secret_key_value == SYNTHETIC_JWT_KEY_32
    assert settings.JWT_ALGORITHM == "HS256"
    assert settings.JWT_EXPIRE_MINUTES == 60


def test_settings_protects_secrets_in_repr_str_and_errors() -> None:
    """Impide exposición de contraseñas y secretos en repr(), str() y errores."""
    settings = Settings(
        _env_file=None,
        DATABASE_URL=SYNTHETIC_DB_URL,
        JWT_SECRET_KEY=SYNTHETIC_JWT_KEY_32,
        ADMIN_EMAIL="admin@example.com",
        ADMIN_PASSWORD=SYNTHETIC_ADMIN_PASS,
    )

    rendered = f"{repr(settings)} {str(settings)}"
    assert "TopSecretDbPass123!" not in rendered
    assert SYNTHETIC_JWT_KEY_32 not in rendered
    assert SYNTHETIC_ADMIN_PASS not in rendered

    short_secret = "too-short-secret-value-123"
    with pytest.raises(ValidationError) as exc_info:
        Settings(
            _env_file=None,
            DATABASE_URL=SYNTHETIC_DB_URL,
            JWT_SECRET_KEY=short_secret,
        )
    assert short_secret not in str(exc_info.value)

    bad_url = "postgresql://user:SecretInBadUrl@:5432/testdb"
    with pytest.raises(ValidationError) as url_exc_info:
        Settings(
            _env_file=None,
            DATABASE_URL=bad_url,
            JWT_SECRET_KEY=SYNTHETIC_JWT_KEY_32,
        )
    assert "SecretInBadUrl" not in str(url_exc_info.value)


@pytest.mark.parametrize(
    "invalid_url",
    [
        "",
        "   ",
        "sqlite:///./local.db",
        "postgresql://",
        "postgresql:///onlydb",
        "postgresql://user:pass@:5432/testdb",
        "postgresql://user:pass@localhost:5432/",
        "postgresql://user:pass@localhost:badport/testdb",
    ],
)
def test_settings_rejects_structurally_invalid_database_urls(invalid_url: str) -> None:
    """Rechaza URLs de base de datos sin estructura PostgreSQL válida sin abrir conexión."""
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            DATABASE_URL=invalid_url,
            JWT_SECRET_KEY=SYNTHETIC_JWT_KEY_32,
        )


def test_settings_rejects_missing_or_invalid_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rechaza faltantes obligatorios, clave < 32 bytes, algoritmo != HS256 y TTL <= 0."""
    for var in ("DATABASE_URL", "JWT_SECRET_KEY", "JWT_ALGORITHM", "JWT_EXPIRE_MINUTES"):
        monkeypatch.delenv(var, raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            DATABASE_URL=SYNTHETIC_DB_URL,
            JWT_SECRET_KEY="a" * 31,
        )

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            DATABASE_URL=SYNTHETIC_DB_URL,
            JWT_SECRET_KEY=SYNTHETIC_JWT_KEY_32,
            JWT_ALGORITHM="RS256",
        )

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            DATABASE_URL=SYNTHETIC_DB_URL,
            JWT_SECRET_KEY=SYNTHETIC_JWT_KEY_32,
            JWT_EXPIRE_MINUTES=0,
        )


def test_get_settings_reads_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    """Comprueba carga bajo demanda desde variables de entorno mediante get_settings()."""
    monkeypatch.setenv("DATABASE_URL", SYNTHETIC_DB_URL)
    monkeypatch.setenv("JWT_SECRET_KEY", SYNTHETIC_JWT_KEY_32)
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "45")

    settings = get_settings(_env_file=None)
    assert settings.database_url_value == SYNTHETIC_DB_URL
    assert settings.jwt_secret_key_value == SYNTHETIC_JWT_KEY_32
    assert settings.JWT_EXPIRE_MINUTES == 45


def test_create_db_engine_hides_sql_parameters() -> None:
    """Verifica que el Engine SQLAlchemy se cree con hide_parameters=True."""
    engine = create_db_engine(SYNTHETIC_DB_URL)
    try:
        assert engine.hide_parameters is True
    finally:
        engine.dispose()
