# ============================================================
"""
@file app/identity/application/ports/password_hasher.py
@author Javier Otero
@brief Puerto de hashing y verificación de contraseñas.

@see specs/identity/plan.md
"""
# ============================================================

from typing import Protocol, runtime_checkable


@runtime_checkable
class PasswordHasher(Protocol):
    """
    @brief Contrato de hashing y verificación segura de contraseñas (RNF-01).
    """

    def hash(self, plain_password: str) -> str:
        """
        @brief Genera un hash seguro a partir de una contraseña en texto plano.

        @param plain_password Contraseña en texto plano.
        @return Representación hasheada para persistencia.
        """
        ...

    def verify(self, plain_password: str, password_hash: str) -> bool:
        """
        @brief Verifica una contraseña en texto plano contra su hash almacenado.

        @param plain_password Contraseña en texto plano recibida.
        @param password_hash Hash almacenado del usuario.
        @return True si la contraseña coincide con el hash.
        """
        ...
