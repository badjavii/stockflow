# ============================================================
"""
@file app/identity/application/ports/token_service.py
@author Javier Otero
@brief Puerto de emisión y validación de tokens de acceso.

@see specs/identity/plan.md
"""
# ============================================================

from dataclasses import dataclass
from typing import Protocol, runtime_checkable
from uuid import UUID

from app.identity.domain.models import Role


@dataclass(frozen=True, slots=True)
class TokenPayload:
    """
    @brief Carga útil inmutable y verificada extraída de un token de acceso.

    @details Transporta el identificador UUID y el perfil declarados en el
             token para contrastarlos con la persistencia vigente.
    """

    user_id: UUID
    role: Role

    def __post_init__(self) -> None:
        if not isinstance(self.user_id, UUID):
            raise ValueError("user_id debe ser un UUID válido.")
        if not isinstance(self.role, Role):
            raise ValueError("role debe ser un miembro válido de Role.")


@runtime_checkable
class TokenService(Protocol):
    """
    @brief Contrato de emisión y decodificación de tokens de acceso (RF-03).
    """

    def create_access_token(self, user_id: UUID, role: Role) -> str:
        """
        @brief Emite un token de acceso firmado para el usuario autenticado.

        @param user_id Identificador UUID del usuario.
        @param role Perfil de autorización del usuario.
        @return Token de acceso serializado.
        """
        ...

    def decode_access_token(self, token: str) -> TokenPayload:
        """
        @brief Valida y decodifica un token de acceso.

        @param token Token Bearer recibido.
        @return TokenPayload con identificador y perfil validados.
        @exception InvalidTokenError Si el token es inválido, expirado o incompleto.
        """
        ...
