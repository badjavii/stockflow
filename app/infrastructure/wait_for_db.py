# ============================================================
"""
@file app/infrastructure/wait_for_db.py
@author Javier Otero
@brief Espera controlada hasta que PostgreSQL acepte conexiones antes de migrar.

@details Utilizado en la secuencia de arranque de Docker Compose previo a
         alembic upgrade head y bootstrap_cli. Mantiene coherencia con las
         variantes de URL PostgreSQL admitidas por DatabaseSettings y
         SQLAlchemy (postgres://, postgresql://, postgresql+psycopg://,
         postgresql+psycopg2://) sin exigir secretos JWT ni administrativos.

@security Nunca imprime la cadena DATABASE_URL, credenciales ni mensajes crudos
          de excepciones en salidas o logs.

@see docker-compose.yml
@see specs/identity/tasks.md
"""
# ============================================================

import sys
import time

import psycopg
from sqlalchemy.engine import make_url

from app.infrastructure.config import SUPPORTED_POSTGRES_DRIVERS, get_database_settings
from app.infrastructure.database import normalize_sqlalchemy_database_url


## @brief Tiempo máximo de espera por PostgreSQL en el arranque, en segundos.
DEFAULT_DB_WAIT_TIMEOUT_SECONDS = 30.0


def build_psycopg_dsn(database_url: str) -> str:
    """
    @brief Convierte cualquier URL PostgreSQL admitida en DSN válido para psycopg.connect().

    @param database_url Cadena de conexión PostgreSQL validada.
    @return Cadena con esquema postgresql:// compatible con psycopg 3.
    @exception ValueError Si el esquema o driver no pertenece a SUPPORTED_POSTGRES_DRIVERS.
    """
    normalized = normalize_sqlalchemy_database_url(database_url)
    parsed = make_url(normalized)
    if parsed.get_backend_name() not in ("postgres", "postgresql") or (
        parsed.drivername not in SUPPORTED_POSTGRES_DRIVERS
    ):
        raise ValueError("DATABASE_URL debe corresponder a un driver PostgreSQL soportado.")
    return parsed.set(drivername="postgresql").render_as_string(hide_password=False)


def wait_for_database(
    *,
    timeout_seconds: float = DEFAULT_DB_WAIT_TIMEOUT_SECONDS,
    poll_interval_seconds: float = 1.0,
) -> None:
    """
    @brief Espera hasta establecer una conexión simple contra PostgreSQL.

    @param timeout_seconds Límite máximo total de espera en segundos.
    @param poll_interval_seconds Pausa entre reintentos de conexión.
    @exception RuntimeError Si PostgreSQL no responde antes de vencer el límite.
    """
    settings = get_database_settings(_env_file=None)
    psycopg_dsn = build_psycopg_dsn(settings.database_url_value)

    deadline = time.monotonic() + timeout_seconds
    while True:
        try:
            with psycopg.connect(psycopg_dsn, connect_timeout=2):
                return
        except psycopg.Error:
            if time.monotonic() >= deadline:
                raise RuntimeError(
                    "PostgreSQL no estuvo disponible dentro del tiempo límite de arranque."
                ) from None
            time.sleep(poll_interval_seconds)


def main() -> int:
    """Punto de entrada CLI previo a migraciones en Docker Compose."""
    try:
        wait_for_database()
        return 0
    except Exception as exc:
        print(f"Error esperando a PostgreSQL ({type(exc).__name__}).", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
