# ============================================================
"""
@file app/identity/adapters/outbound/persistence/user_repository.py
@author Javier Otero
@brief Adaptador PostgreSQL/SQLAlchemy del puerto UserRepository.

@details Implementa las consultas e inserciones sobre la tabla users sin
         ejecutar commits independientes, utilizando savepoints mediante
         session.begin_nested() para aislar y traducir conflictos de
         integridad estrictamente por SQLSTATE y constraint_name.

@security Impide la exposición de parámetros SQL, hashes o correos en
          trazas suprimiendo el encadenamiento crudo de IntegrityError.

@see specs/identity/plan.md
@see app/identity/application/ports/user_repository.py
"""
# ============================================================

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.identity.adapters.outbound.persistence.mapper import UserMapper
from app.identity.adapters.outbound.persistence.models import UserModel
from app.identity.domain.exceptions import (
    AdminBootstrapConflictError,
    EmailAlreadyExistsError,
    IdentityError,
    IdentityPersistenceError,
)
from app.identity.domain.models import Role, User, normalize_email


# ============================================================
# Constantes de diagnóstico de restricciones PostgreSQL
# ============================================================

## @brief Nombres reconocidos para la restricción única de correo en users.
_EMAIL_UNIQUE_CONSTRAINTS = ("users_email_key", "uq_users_email")

## @brief Nombre del índice único parcial que garantiza como máximo un ADMIN.
_SINGLE_ADMIN_INDEX = "uq_users_single_admin"

## @brief Código SQLSTATE de PostgreSQL para violación de unicidad.
_PG_UNIQUE_VIOLATION = "23505"


def _classify_integrity_error(exc: IntegrityError) -> IdentityError:
    """
    @brief Traduce un IntegrityError de PostgreSQL mediante SQLSTATE y constraint_name.

    @param exc Excepción de integridad capturada tras flush().

    @return EmailAlreadyExistsError, AdminBootstrapConflictError o IdentityPersistenceError.
    """
    orig = getattr(exc, "orig", None)
    diag = getattr(orig, "diag", None)
    constraint_name = getattr(diag, "constraint_name", None)
    pgcode = getattr(orig, "pgcode", None) or getattr(orig, "sqlstate", None)

    if pgcode == _PG_UNIQUE_VIOLATION:
        if constraint_name in _EMAIL_UNIQUE_CONSTRAINTS:
            return EmailAlreadyExistsError("El correo electrónico ya se encuentra registrado.")
        if constraint_name == _SINGLE_ADMIN_INDEX:
            return AdminBootstrapConflictError("Ya existe un usuario administrador registrado.")

    return IdentityPersistenceError("Error de integridad al persistir el usuario.")


# ============================================================
# Repositorio PostgreSQL/SQLAlchemy de usuarios
# ============================================================


class SqlAlchemyUserRepository:
    """
    @brief Implementación PostgreSQL del puerto UserRepository (DIP, ISP).

    @details Depende de una Session SQLAlchemy administrada externamente en
             el límite transaccional de la operación.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, user_id: UUID) -> User | None:
        """
        @brief Recupera un usuario por su UUID desde la tabla users.

        @param user_id Identificador UUID del usuario.
        @return Entidad User mapeada si existe; None en caso contrario.
        """
        model = self._session.get(UserModel, user_id)
        if model is None:
            return None
        return UserMapper.to_domain(model)

    def get_by_email(self, email: str) -> User | None:
        """
        @brief Busca un usuario aplicando normalización strip().lower() sobre el correo.

        @param email Correo electrónico consultado.
        @return Entidad User mapeada si existe; None en caso contrario.
        """
        normalized = normalize_email(email)
        stmt = select(UserModel).where(UserModel.email == normalized)
        model = self._session.scalar(stmt)
        if model is None:
            return None
        return UserMapper.to_domain(model)

    def exists_by_role(self, role: Role) -> bool:
        """
        @brief Comprueba si existe al menos un usuario con el perfil indicado.

        @param role Perfil de autorización buscado.
        @return True si existe al menos un registro con ese perfil.
        """
        stmt = select(UserModel.id).where(UserModel.role == role.value).limit(1)
        return self._session.scalar(stmt) is not None

    def add(self, user: User) -> User:
        """
        @brief Inserta un usuario dentro de un savepoint sin confirmar la transacción.

        @param user Entidad User validada a persistir.
        @return Entidad User persistida y normalizada desde el modelo ORM.

        @exception EmailAlreadyExistsError Si el correo ya existe en users.
        @exception AdminBootstrapConflictError Si ya existe un ADMIN registrado.
        @exception IdentityPersistenceError Si ocurre otro fallo de integridad.
        """
        model = UserMapper.to_model(user)
        try:
            with self._session.begin_nested():
                self._session.add(model)
                self._session.flush()
        except IntegrityError as exc:
            raise _classify_integrity_error(exc) from None
        return UserMapper.to_domain(model)
