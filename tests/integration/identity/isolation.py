# ============================================================
"""
@file tests/integration/identity/isolation.py
@author Javier Otero
@brief Validación de aislamiento y pertenencia para la base PostgreSQL de pruebas.

@details Exige una base temporal desechable explícitamente autorizada
         mediante TEST_DATABASE_URL, TEST_DATABASE_ISOLATED=1 y un marcador
         único TEST_DATABASE_MARKER verificado contra el catálogo de la
         instancia antes de ejecutar migraciones, downgrades o TRUNCATE.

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

## @brief Prefijo del marcador registrado en el comentario de la base temporal.
EPHEMERAL_MARKER_PREFIX = "stockflow-ephemeral-test:"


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


def format_ephemeral_database_comment(marker: str) -> str:
    """
    @brief Construye el comentario esperado en la base temporal aprovisionada.

    @param marker Marcador único generado al crear la instancia temporal.
    @return Cadena identificadora registrada en PostgreSQL.
    """
    cleaned = marker.strip()
    if not cleaned:
        raise ValueError("El marcador temporal de pruebas no puede estar vacío.")
    return f"{EPHEMERAL_MARKER_PREFIX}{cleaned}"


def resolve_authorized_test_database_url(
    *,
    test_database_url: str | None,
    isolated_flag: str | None,
    test_marker: str | None = None,
    dev_database_url: str | None = None,
    dotenv_database_url: str | None = None,
) -> str | None:
    """
    @brief Valida y devuelve una URL PostgreSQL aislada y autorizada para pruebas.

    @details Nunca realiza respaldo hacia DATABASE_URL. Exige
             TEST_DATABASE_URL, TEST_DATABASE_ISOLATED=1 y TEST_DATABASE_MARKER.
             Si falta cualquiera de ellos, devuelve None para omitir pruebas sin
             modificar datos. Si apunta a desarrollo o carece de aislamiento,
             lanza ValueError antes de cualquier operación destructiva.

    @param test_database_url Valor explícito de TEST_DATABASE_URL.
    @param isolated_flag Valor de TEST_DATABASE_ISOLATED.
    @param test_marker Marcador único TEST_DATABASE_MARKER del entorno temporal.
    @param dev_database_url Valor opcional de DATABASE_URL en entorno.
    @param dotenv_database_url Valor opcional de DATABASE_URL en .env local.

    @return URL validada o None cuando no hay base temporal autorizada.

    @exception ValueError Si la URL apunta a desarrollo o incumple aislamiento.
    """
    if not test_database_url or not test_database_url.strip():
        return None
    if not isolated_flag or isolated_flag.strip().lower() not in _TRUTHY_FLAGS:
        return None
    if not test_marker or not test_marker.strip():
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


def verify_ephemeral_database_ownership(
    *,
    current_database: str,
    database_comment: str | None,
    expected_marker: str,
) -> None:
    """
    @brief Verifica que la instancia conectada pertenezca al entorno temporal aprovisionado.

    @param current_database Nombre devuelto por current_database() en PostgreSQL.
    @param database_comment Comentario de pg_database devuelto por shobj_description().
    @param expected_marker Marcador único esperado en TEST_DATABASE_MARKER.

    @exception ValueError Si la base es reservada o no posee el marcador esperado.
    """
    if current_database.strip().lower() in _RESERVED_DATABASE_NAMES:
        raise ValueError("La instancia conectada corresponde a una base reservada o de desarrollo.")

    expected_comment = format_ephemeral_database_comment(expected_marker)
    if (database_comment or "").strip() != expected_comment:
        raise ValueError(
            "La base de datos conectada no coincide con el marcador del entorno temporal aprovisionado."
        )
