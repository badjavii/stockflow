# ============================================================
"""
@file app/identity/adapters/inbound/bootstrap_cli.py
@author Javier Otero
@brief Procedimiento CLI explícito para inicializar el usuario ADMIN (RF-02).

@details Ejecuta BootstrapAdmin dentro de una transacción controlada tras
         aplicar las migraciones Alembic y antes del arranque normal de la API.
         Confirma la transacción antes de informar éxito, revierte ante fallos,
         libera los recursos del Engine y evita exponer información sensible.

@security Nunca imprime contraseñas, hashes, URLs con credenciales ni claves JWT.

@see specs/identity/plan.md
@see specs/identity/tasks.md
"""
# ============================================================

import sys
from typing import TextIO

from pydantic import ValidationError
from sqlalchemy.orm import Session, sessionmaker

from app.identity.adapters.outbound.argon2_hasher import Argon2PasswordHasher
from app.identity.adapters.outbound.persistence.user_repository import SqlAlchemyUserRepository
from app.identity.application.bootstrap_admin import BootstrapAdmin
from app.identity.domain.exceptions import IdentityError
from app.infrastructure.config import Settings, get_settings
from app.infrastructure.database import create_db_engine, create_session_factory, session_scope


def run_bootstrap(
    settings: Settings | None = None,
    *,
    session_factory: sessionmaker[Session] | None = None,
    out: TextIO | None = None,
    err: TextIO | None = None,
) -> int:
    """
    @brief Ejecuta la inicialización del ADMIN inicial dentro de una transacción.

    @param settings Configuración opcional inyectable (por defecto get_settings()).
    @param session_factory Factoría opcional de sesiones SQLAlchemy para pruebas.
    @param out Flujo de salida estándar para mensajes informativos no sensibles.
    @param err Flujo de error estándar para diagnósticos acotados sin secretos.

    @return Código de salida 0 si finaliza con éxito o idempotente; 1 ante fallo.
    """
    stdout = out if out is not None else sys.stdout
    stderr = err if err is not None else sys.stderr

    try:
        active_settings = settings if settings is not None else get_settings()
    except ValidationError:
        print(
            "Error de configuración: revise las variables de entorno requeridas.",
            file=stderr,
        )
        return 1

    engine = None
    try:
        if session_factory is None:
            engine = create_db_engine(active_settings.database_url_value)
            active_factory = create_session_factory(engine)
        else:
            active_factory = session_factory

        with session_scope(active_factory) as session:
            repository = SqlAlchemyUserRepository(session)
            hasher = Argon2PasswordHasher()
            result = BootstrapAdmin(repository, hasher).execute(
                active_settings.ADMIN_EMAIL,
                active_settings.admin_password_value,
            )

        status_msg = (
            "Bootstrap ADMIN completado: cuenta creada."
            if result.created
            else "Bootstrap ADMIN completado: cuenta existente preservada."
        )
        print(status_msg, file=stdout)
        return 0
    except IdentityError as exc:
        print(f"Error en bootstrap ADMIN: {exc}", file=stderr)
        return 1
    except Exception:
        print(
            "Error inesperado de infraestructura durante el bootstrap ADMIN.",
            file=stderr,
        )
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(run_bootstrap())
