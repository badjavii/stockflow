# ============================================================
"""
@file app/identity/application/authorization.py
@author Javier Otero
@brief Reglas de autorización por perfil de usuario (RF-04, RN-ID-07).

@details Separa explícitamente las operaciones administrativas (Role.ADMIN) de
         las reservadas a clientes (Role.CUSTOMER), sin jerarquías implícitas
         que otorguen permisos de cliente al administrador.

@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================

from app.identity.domain.exceptions import InsufficientPermissionsError
from app.identity.domain.models import AuthenticatedUser, Role


def authorize_role(user: AuthenticatedUser, required_role: Role) -> AuthenticatedUser:
    """
    @brief Exige coincidencia exacta entre el perfil autenticado y el perfil requerido.

    @param user Identidad autenticada resuelta.
    @param required_role Perfil exacto autorizado para la operación.

    @return La misma instancia AuthenticatedUser cuando posee el perfil requerido.

    @exception InsufficientPermissionsError Si el usuario no posee exactamente ese perfil.
    """
    if (
        not isinstance(user, AuthenticatedUser)
        or not isinstance(required_role, Role)
        or user.role is not required_role
    ):
        raise InsufficientPermissionsError(
            "El perfil autenticado no posee permisos para esta operación."
        )
    return user


def ensure_admin(user: AuthenticatedUser) -> AuthenticatedUser:
    """
    @brief Exige explícitamente el perfil Role.ADMIN para operaciones administrativas.

    @param user Identidad autenticada resuelta.
    @return La misma instancia AuthenticatedUser cuando su perfil es ADMIN.
    @exception InsufficientPermissionsError Si el usuario no tiene perfil ADMIN.
    """
    return authorize_role(user, Role.ADMIN)


def ensure_customer(user: AuthenticatedUser) -> AuthenticatedUser:
    """
    @brief Exige explícitamente el perfil Role.CUSTOMER sin herencia desde ADMIN.

    @param user Identidad autenticada resuelta.
    @return La misma instancia AuthenticatedUser cuando su perfil es CUSTOMER.
    @exception InsufficientPermissionsError Si el usuario no tiene perfil CUSTOMER.
    """
    return authorize_role(user, Role.CUSTOMER)
