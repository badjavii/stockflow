# ============================================================
"""
@file app/identity/application/authenticate_user.py
@author Javier Otero
@brief Caso de uso de autenticación de credenciales y emisión de JWT (RF-03).

@details Normaliza y valida el correo electrónico, verifica la contraseña
         preservando su contenido exacto mediante PasswordHasher, exige cuenta
         activa (is_active=True) y rechaza uniformemente credenciales inválidas.

@security Ejecuta una verificación contra un hash Argon2id sintético cuando
          el usuario no existe para reducir diferencias temporales evidentes
          sin generar un nuevo hash costoso por intento fallido ni afirmar
          tiempo constante absoluto.

@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================

from app.identity.application.ports.password_hasher import PasswordHasher
from app.identity.application.ports.token_service import TokenService
from app.identity.application.ports.user_repository import UserRepository
from app.identity.domain.exceptions import InvalidCredentialsError, InvalidEmailError
from app.identity.domain.models import validate_email


# ============================================================
# Constantes del caso de uso
# ============================================================

## @brief Mensaje uniforme ante correo inválido, inexistente, clave errónea o cuenta inactiva.
_INVALID_CREDENTIALS_MESSAGE = "Credenciales de acceso inválidas."

## @brief Hash Argon2id sintético válido usado cuando el usuario consultado no existe.
_DUMMY_PASSWORD_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$R2yG6+BwyodBjO9sKKzDwA$"
    "sx90wi884Yw/9Fv8ugFjC22YkHJ9DxnJccH3q+b9EVk"
)


class AuthenticateUser:
    """
    @brief Autentica un usuario por correo y contraseña y emite un token JWT (RF-03).
    """

    def __init__(
        self,
        user_repository: UserRepository,
        password_hasher: PasswordHasher,
        token_service: TokenService,
    ) -> None:
        self._user_repository = user_repository
        self._password_hasher = password_hasher
        self._token_service = token_service

    def execute(self, email: str, plain_password: str) -> str:
        """
        @brief Verifica credenciales activas y emite un token de acceso JWT.

        @param email Correo electrónico ingresado en la solicitud de acceso.
        @param plain_password Contraseña en texto plano conservada sin modificaciones.

        @return Token JWT firmado mediante TokenService.

        @exception InvalidCredentialsError Si el correo es inválido, el usuario no existe,
                                           la contraseña no coincide o la cuenta está inactiva.

        @security Nunca incluye contraseñas, hashes ni motivos discriminantes en el error.
        """
        try:
            normalized_email = validate_email(email)
        except InvalidEmailError:
            raise InvalidCredentialsError(_INVALID_CREDENTIALS_MESSAGE) from None

        if not isinstance(plain_password, str):
            raise InvalidCredentialsError(_INVALID_CREDENTIALS_MESSAGE)

        user = self._user_repository.get_by_email(normalized_email)
        if user is None:
            self._password_hasher.verify(plain_password, _DUMMY_PASSWORD_HASH)
            raise InvalidCredentialsError(_INVALID_CREDENTIALS_MESSAGE)

        password_matches = self._password_hasher.verify(plain_password, user.password_hash)
        if not password_matches or not user.is_active:
            raise InvalidCredentialsError(_INVALID_CREDENTIALS_MESSAGE)

        return self._token_service.create_access_token(user.id, user.role)
