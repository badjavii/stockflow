# ============================================================
"""
@file app/identity/application/ports/user_repository.py
@author Javier Otero
@brief Puerto de persistencia para la entidad User.

@see specs/identity/plan.md
"""
# ============================================================

from typing import Protocol, runtime_checkable
from uuid import UUID

from app.identity.domain.models import Role, User


@runtime_checkable
class UserRepository(Protocol):
    """
    @brief Contrato mínimo de consulta y persistencia de usuarios (DIP, ISP).
    """

    def get_by_id(self, user_id: UUID) -> User | None:
        """
        @brief Recupera un usuario por su identificador UUID.

        @param user_id Identificador UUID del usuario.
        @return Entidad User si existe; None en caso contrario.
        """
        ...

    def get_by_email(self, email: str) -> User | None:
        """
        @brief Recupera un usuario por su correo electrónico normalizado.

        @param email Correo electrónico a consultar.
        @return Entidad User si existe; None en caso contrario.
        """
        ...

    def exists_by_role(self, role: Role) -> bool:
        """
        @brief Indica si existe al menos un usuario con el perfil indicado.

        @param role Perfil de autorización a comprobar.
        @return True si existe al menos un usuario con ese perfil.
        """
        ...

    def add(self, user: User) -> User:
        """
        @brief Registra un nuevo usuario en persistencia.

        @param user Entidad User a almacenar.
        @return Entidad User persistida.

        @exception EmailAlreadyExistsError Si ya existe un usuario con el mismo correo.
        @exception AdminBootstrapConflictError Si se intenta registrar un segundo ADMIN.
        @exception IdentityPersistenceError Si ocurre otro error de integridad o persistencia.
        """
        ...
