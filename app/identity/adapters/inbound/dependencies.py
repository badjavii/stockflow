# ============================================================
"""
@file app/identity/adapters/inbound/dependencies.py
@author Javier Otero
@brief Dependencias FastAPI de configuración, sesión, autenticación y autorización (T-ID-05).

@details Provee acceso perezoso seguro al Engine compartido por aplicación,
         sesiones SQLAlchemy aisladas por solicitud HTTP, adaptadores
         criptográficos y las dependencias reutilizables get_current_user,
         require_admin y require_customer para Identity, Orders e Inventory.

@security Nunca crea un Engine por petición ni comparte sesiones entre
          peticiones concurrentes; get_current_user expone únicamente el
          contrato inmutable AuthenticatedUser(user_id, role).

@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================

from collections.abc import Iterator
from functools import lru_cache
import threading
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session, sessionmaker

from app.identity.adapters.outbound.argon2_hasher import Argon2PasswordHasher
from app.identity.adapters.outbound.jwt_token_service import PyJWTTokenService
from app.identity.adapters.outbound.persistence.user_repository import SqlAlchemyUserRepository
from app.identity.application.authorization import ensure_admin, ensure_customer
from app.identity.application.ports.password_hasher import PasswordHasher
from app.identity.application.ports.token_service import TokenService
from app.identity.application.resolve_identity import ResolveAuthenticatedUser
from app.identity.domain.models import AuthenticatedUser
from app.infrastructure.config import Settings, get_settings
from app.infrastructure.database import create_db_engine, create_session_factory


# ============================================================
# Esquema OAuth2 y sincronización perezosa de infraestructura
# ============================================================

## @brief Esquema OAuth2 Bearer estándar compatible con Swagger UI (/auth/token).
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

## @brief Cerrojo de respaldo cuando se invoca fuera de un ciclo lifespan iniciado.
_FALLBACK_STATE_LOCK = threading.Lock()


def get_settings_dependency(request: Request) -> Settings:
    """
    @brief Obtiene Settings bajo demanda y lo cachea en app.state sin efectos al importar.

    @param request Petición HTTP entrante con acceso a app.state.
    @return Instancia validada de Settings.
    """
    cached = getattr(request.app.state, "settings", None)
    if cached is not None:
        return cached
    lock = getattr(request.app.state, "_state_lock", _FALLBACK_STATE_LOCK)
    with lock:
        cached = getattr(request.app.state, "settings", None)
        if cached is None:
            cached = get_settings()
            request.app.state.settings = cached
        return cached


def get_session_factory(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings_dependency)],
) -> sessionmaker[Session]:
    """
    @brief Obtiene o inicializa una única factoría de sesiones y Engine por aplicación.

    @param request Petición HTTP con referencia a app.state.
    @param settings Configuración de aplicación validada.

    @return Factoría sessionmaker vinculada al Engine compartido de la aplicación.
    """
    factory = getattr(request.app.state, "session_factory", None)
    if factory is not None:
        return factory
    lock = getattr(request.app.state, "_state_lock", _FALLBACK_STATE_LOCK)
    with lock:
        factory = getattr(request.app.state, "session_factory", None)
        if factory is None:
            engine = create_db_engine(settings.database_url_value)
            factory = create_session_factory(engine)
            request.app.state.db_engine = engine
            request.app.state._owns_db_engine = True
            request.app.state.session_factory = factory
        return factory


def get_db_session(
    session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> Iterator[Session]:
    """
    @brief Entrega una sesión SQLAlchemy independiente por unidad de ejecución HTTP.

    @details Garantiza cierre de recursos al finalizar y rollback ante excepciones,
             sin compartir instancias Session entre solicitudes concurrentes.

    @param session_factory Factoría compartida de sesiones.
    @return Generador con una Session aislada para la petición actual.
    """
    session = session_factory()
    try:
        yield session
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# ============================================================
# Adaptadores criptográficos y dependencias de seguridad
# ============================================================


@lru_cache(maxsize=1)
def get_password_hasher() -> PasswordHasher:
    """
    @brief Provee una instancia reutilizable de Argon2PasswordHasher.

    @return Adaptador Argon2id conforme a PasswordHasher.
    """
    return Argon2PasswordHasher()


def get_token_service(
    settings: Annotated[Settings, Depends(get_settings_dependency)],
) -> TokenService:
    """
    @brief Construye PyJWTTokenService con los parámetros de seguridad vigentes.

    @param settings Configuración validada con clave JWT, algoritmo HS256 y TTL.
    @return Implementación HS256 del puerto TokenService.
    """
    return PyJWTTokenService(
        settings.jwt_secret_key_value,
        algorithm=settings.JWT_ALGORITHM,
        expire_minutes=settings.JWT_EXPIRE_MINUTES,
    )


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    token_service: Annotated[TokenService, Depends(get_token_service)],
    session: Annotated[Session, Depends(get_db_session)],
) -> AuthenticatedUser:
    """
    @brief Resuelve y valida la identidad autenticada vigente desde un token Bearer.

    @param token Token JWT extraído de la cabecera Authorization: Bearer.
    @param token_service Servicio JWT para verificación criptográfica y temporal.
    @param session Sesión aislada para validar existencia, estado y rol vigente en BD.

    @return Contrato inmutable AuthenticatedUser(user_id, role).

    @exception InvalidTokenError Si el token es inválido, expirado o incompleto (401).
    @exception UserNotFoundError Si el usuario ya no existe en persistencia (401).
    @exception InactiveUserError Si la cuenta está desactivada (401).
    @exception RoleMismatchError Si el rol persistido difiere del claim role (401).
    """
    return ResolveAuthenticatedUser(
        token_service=token_service,
        user_repository=SqlAlchemyUserRepository(session),
    ).execute(token)


def require_admin(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> AuthenticatedUser:
    """
    @brief Restringe la operación exclusivamente a usuarios autenticados con perfil ADMIN.

    @param current_user Identidad verificada mediante get_current_user.
    @return AuthenticatedUser cuando su perfil es Role.ADMIN.
    @exception InsufficientPermissionsError Si el perfil autenticado es distinto de ADMIN (403).
    """
    return ensure_admin(current_user)


def require_customer(
    current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
) -> AuthenticatedUser:
    """
    @brief Restringe la operación exclusivamente a usuarios autenticados con perfil CUSTOMER.

    @param current_user Identidad verificada mediante get_current_user.
    @return AuthenticatedUser cuando su perfil es Role.CUSTOMER.
    @exception InsufficientPermissionsError Si el usuario es ADMIN u otro perfil (403).
    """
    return ensure_customer(current_user)
