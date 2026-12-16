# ============================================================
"""
@file tests/integration/identity/isolation.py
@author Javier Otero
@brief Validación de aislamiento para la base PostgreSQL de pruebas.

@details Impide ejecutar migraciones, downgrades o TRUNCATE sobre bases de
         desarrollo o compartidas, exigiendo configuración explícita y
         verificando múltiples indicadores independientes del nombre de BD.

@see specs/identity/tasks.md
"""
# ============================================================

from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError


# ============================================================
# Constantes de resguardo para bases de desarrollo
# ============================================================

## @brief Nombres de bases de datos reservados que no deben usarse como base temporal de pruebas.
_RESERVED_DATABASE_NAMES = frozenset({"stockflow", "postgres", "template0", "template1"})

## @brief Nombres de host típicos del servicio de desarrollo en Docker Compose.
_RESERVED_DEV_HOSTS = frozenset({"db"})

## @brief Valores afirmativos admitidos para TEST_DATABASE_ISOLATED.
_TRUTHY_FLAGS = frozenset({"1", "true", "yes"})


def _normalize_target(raw_url: str) -> tuple[str, int, str]:
    """Extrae (host_normalizado, puerto, base_de_datos) de una URL PostgreSQL."""
    parsed = make_url(raw_url.strip())
    if parsed.get_backend_name() != "postgresql" or not parsed.host or not parsed.database:
        raise ValueError("La URL de pruebas debe ser una URL PostgreSQL válida con host y base.")
    host = parsed.host.strip().lower()
    if host in ("127.0.0.1", "::1"):
        host = "localhost"
    port = parsed.port or 5432
    database = parsed.database.strip()
    return host, port, database


def resolve_authorized_test_database_url(
    *,
    test_database_url: str | None,
    isolated_flag: str | None,
    dev_database_url: str | None = None,
    dotenv_database_url: str | None = None,
) -> str | None:
    """
    @brief Valida y devuelve una URL PostgreSQL aislada y autorizada para pruebas.

    @details Nunca realiza respaldo hacia DATABASE_URL. Si falta
             TEST_DATABASE_URL o TEST_DATABASE_ISOLATED no está autorizado,
             devuelve None para omitir pruebas sin tocar datos. Si la URL de
             pruebas apunta a desarrollo o incumple garantías de aislamiento,
             lanza ValueError antes de cualquier operación destructiva.

    @param test_database_url Valor explícito de TEST_DATABASE_URL.
    @param isolated_flag Valor de TEST_DATABASE_ISOLATED.
    @param dev_database_url Valor opcional de DATABASE_URL en entorno.
    @param dotenv_database_url Valor opcional de DATABASE_URL en .env local.

    @return URL validada o None cuando no hay base temporal autorizada.

    @exception ValueError Si la URL apunta a desarrollo o carece de aislamiento.
    """
    if not test_database_url or not test_database_url.strip():
        return None
    if not isolated_flag or isolated_flag.strip().lower() not in _TRUTHY_FLAGS:
        return None

    try:
        target = _normalize_target(test_database_url)
    except ArgumentError as exc:
        raise ValueError("TEST_DATABASE_URL no es una URL PostgreSQL válida.") from exc

    target_host, _, target_db = target
    if target_host in _RESERVED_DEV_HOSTS:
        raise ValueError("Se rechaza ejecutar pruebas de integración contra el host de desarrollo 'db'.")
    if target_db.lower() in _RESERVED_DATABASE_NAMES:
        raise ValueError("Se rechaza ejecutar pruebas destructivas sobre bases reservadas o de desarrollo.")

    for candidate in (dev_database_url, dotenv_database_url):
        if candidate and candidate.strip():
            try:
                dev_target = _normalize_target(candidate)
            except (ArgumentError, ValueError):
                continue
            if target == dev_target:
                raise ValueError("TEST_DATABASE_URL coincide con la base configurada para desarrollo.")

    return test_database_url.strip()
