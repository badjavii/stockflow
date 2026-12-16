# ============================================================
"""
@file app/identity/application/resolve_identity.py
@author Javier Otero
@brief Caso de uso de resolución y verificación vigente del usuario autenticado (RF-04).

@details Decodifica el token Bearer mediante TokenService y contrasta en
         UserRepository la existencia del usuario, su estado activo y la
         coincidencia del perfil vigente antes de exponer AuthenticatedUser.

@security Los módulos consumidores reciben únicamente AuthenticatedUser(user_id, role),
          nunca la entidad User completa ni credenciales almacenadas.

@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================

from app.identity.application.ports.token_service import TokenService
from app.identity.application.ports.user_repository import UserRepository
from app.identity.domain.exceptions import (
    InactiveUserError,
    RoleMismatchError,
    UserNotFoundError,
)
from app.identity.domain.models import AuthenticatedUser


class ResolveAuthenticatedUser:
    """
    @brief Resuelve la identidad mínima verificada de un token JWT vigente (RF-04).
    """

    def __init__(self, token_service: TokenService, user_repository: UserRepository) -> None:
        self._token_service = token_service
        self._user_repository = user_repository

    def execute(self, token: str) -> AuthenticatedUser:
        """
        @brief Valida el token y verifica existencia, estado activo y rol en persistencia.

        @param token Token Bearer recibido desde el adaptador de entrada.

        @return Contrato inmutable AuthenticatedUser con user_id y role vigentes.

        @exception InvalidTokenError Si el token falla verificación criptográfica o temporal.
        @exception UserNotFoundError Si el usuario referenciado no existe en persistencia.
        @exception InactiveUserError Si la cuenta está desactivada (is_active=False).
        @exception RoleMismatchError Si el rol persistido difiere del perfil declarado en el token.
        """
        payload = self._token_service.decode_access_token(token)
        user = self._user_repository.get_by_id(payload.user_id)
        if user is None:
            raise UserNotFoundError("El usuario autenticado ya no existe.")
        if not user.is_active:
            raise InactiveUserError("La cuenta de usuario se encuentra inactiva.")
        if user.role is not payload.role:
            raise RoleMismatchError("El perfil del token no coincide con el perfil vigente.")
        return AuthenticatedUser(user_id=user.id, role=user.role)
