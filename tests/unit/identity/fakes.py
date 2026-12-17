# ============================================================
"""
@file tests/unit/identity/fakes.py
@author Javier Otero
@brief Dobles en memoria de los puertos de Identity & Access.

@details Proveen implementaciones sintéticas en memoria de UserRepository,
         PasswordHasher y TokenService para pruebas unitarias aisladas de
         PostgreSQL, Argon2 real y PyJWT (RNF-07).

@see specs/identity/plan.md
@see specs/identity/tasks.md
"""
# ============================================================

from dataclasses import replace
from uuid import UUID, uuid4

from app.identity.application.ports.token_service import TokenPayload
from app.identity.domain.exceptions import (
    AdminBootstrapConflictError,
    EmailAlreadyExistsError,
    IdentityPersistenceError,
    InvalidTokenError,
)
from app.identity.domain.models import Role, User, normalize_email


# ============================================================
# Dobles en memoria para pruebas unitarias
# ============================================================


class FakeUserRepository:
    """
    @brief Doble en memoria de UserRepository para pruebas unitarias.

    @details Almacena copias aisladas de User indexadas por UUID y aplica
             unicidad de correo electrónico normalizado.
    """

    def __init__(self, initial_users: list[User] | None = None) -> None:
        self._users: dict[UUID, User] = {}
        for user in initial_users or []:
            self.add(user)

    def get_by_id(self, user_id: UUID) -> User | None:
        """
        @brief Obtiene una copia del usuario por su UUID si existe.

        @param user_id Identificador UUID del usuario.
        @return Copia de User o None si no existe.
        """
        user = self._users.get(user_id)
        return replace(user) if user is not None else None

    def get_by_email(self, email: str) -> User | None:
        """
        @brief Busca un usuario aplicando normalización strip().lower() sobre el correo.

        @param email Correo electrónico a consultar.
        @return Copia de User o None si no existe.
        """
        normalized = normalize_email(email)
        for user in self._users.values():
            if user.email == normalized:
                return replace(user)
        return None

    def exists_by_role(self, role: Role) -> bool:
        """
        @brief Indica si existe al menos un usuario registrado con el perfil indicado.

        @param role Perfil a comprobar.
        @return True si existe al menos un usuario con ese rol.
        """
        return any(user.role == role for user in self._users.values())

    def add(self, user: User) -> User:
        """
        @brief Persiste una copia de User reproduciendo restricciones de PostgreSQL.

        @param user Entidad User a registrar.
        @return Copia de la entidad almacenada.
        @exception IdentityPersistenceError Si ya existe un usuario con el mismo UUID.
        @exception EmailAlreadyExistsError Si ya existe un usuario con el mismo correo.
        @exception AdminBootstrapConflictError Si se intenta registrar un segundo ADMIN.
        """
        if user.id in self._users:
            raise IdentityPersistenceError("Ya existe un usuario con el mismo identificador UUID.")
        if any(existing.email == user.email for existing in self._users.values()):
            raise EmailAlreadyExistsError("El correo electrónico ya se encuentra registrado.")
        if user.role is Role.ADMIN and self.exists_by_role(Role.ADMIN):
            raise AdminBootstrapConflictError("Ya existe un usuario ADMIN registrado.")
        stored = replace(user)
        self._users[stored.id] = stored
        return replace(stored)


class FakePasswordHasher:
    """
    @brief Doble sintético de PasswordHasher sin dependencias criptográficas.
    """

    ## @brief Prefijo sintético para distinguir hashes generados en memoria.
    _PREFIX = "fake-argon2:"

    def hash(self, plain_password: str) -> str:
        """
        @brief Genera un hash sintético determinista para pruebas unitarias.

        @param plain_password Contraseña en texto plano.
        @return Cadena prefijada sintética.
        """
        return f"{self._PREFIX}{plain_password}"

    def verify(self, plain_password: str, password_hash: str) -> bool:
        """
        @brief Compara una contraseña en texto plano contra un hash sintético.

        @param plain_password Contraseña recibida.
        @param password_hash Hash sintético almacenado.
        @return True si coincide con el hash esperado.
        """
        return password_hash == f"{self._PREFIX}{plain_password}"


class FakeTokenService:
    """
    @brief Doble en memoria de TokenService para pruebas unitarias sin PyJWT.
    """

    def __init__(self) -> None:
        self._issued: dict[str, TokenPayload] = {}
        self._expired: set[str] = set()

    def create_access_token(self, user_id: UUID, role: Role) -> str:
        """
        @brief Genera un token sintético asociado a user_id y role.

        @param user_id Identificador UUID del usuario.
        @param role Perfil del usuario.
        @return Token sintético único en memoria.
        """
        token = f"fake-jwt-{uuid4()}"
        self._issued[token] = TokenPayload(user_id=user_id, role=role)
        return token

    def expire_token(self, token: str) -> None:
        """
        @brief Marca un token emitido como expirado para simular caducidad en pruebas.

        @param token Token a invalidar por expiración.
        """
        self._expired.add(token)

    def decode_access_token(self, token: str) -> TokenPayload:
        """
        @brief Valida un token sintético y devuelve su carga útil.

        @param token Token sintético recibido.
        @return TokenPayload asociado al token.
        @exception InvalidTokenError Si el token no fue emitido o fue marcado expirado.
        """
        if token in self._expired or token not in self._issued:
            raise InvalidTokenError("El token de acceso es inválido o ha expirado.")
        return self._issued[token]
