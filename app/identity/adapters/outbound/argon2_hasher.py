# ============================================================
"""
@file app/identity/adapters/outbound/argon2_hasher.py
@author Javier Otero
@brief Adaptador pwdlib[argon2] del puerto PasswordHasher.

@details Encapsula PasswordHash.recommended() para generar hashes Argon2id
         con sales aleatorias gestionadas por la biblioteca y verificar
         contraseñas conservando exactamente su contenido original.

@security Nunca registra ni incluye contraseñas o hashes en mensajes de error.

@see app/identity/application/ports/password_hasher.py
@see specs/identity/spec.md
"""
# ============================================================

from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError


class Argon2PasswordHasher:
    """
    @brief Implementación Argon2id del puerto PasswordHasher mediante pwdlib (RNF-01).
    """

    def __init__(self) -> None:
        self._hasher = PasswordHash.recommended()

    def hash(self, plain_password: str) -> str:
        """
        @brief Genera un hash Argon2id con sal aleatoria para la contraseña recibida.

        @param plain_password Contraseña en texto plano sin alterar su contenido.

        @return Hash Argon2id listo para almacenamiento seguro.

        @exception ValueError Si el valor recibido no es una cadena válida.

        @security Nunca incluye la contraseña recibida en mensajes de error.
        """
        if not isinstance(plain_password, str):
            raise ValueError("La contraseña debe ser una cadena válida.")
        return self._hasher.hash(plain_password)

    def verify(self, plain_password: str, password_hash: str) -> bool:
        """
        @brief Verifica una contraseña en texto plano contra un hash Argon2 almacenado.

        @param plain_password Contraseña en texto plano sin modificaciones.
        @param password_hash Hash almacenado del usuario.

        @return True si coincide; False ante contraseña incorrecta o hash malformado.
        """
        if not isinstance(plain_password, str) or not isinstance(password_hash, str):
            return False
        if not password_hash:
            return False
        try:
            return bool(self._hasher.verify(plain_password, password_hash))
        except (PwdlibError, ValueError, TypeError):
            return False
