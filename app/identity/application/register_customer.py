# ============================================================
"""
@file app/identity/application/register_customer.py
@author Javier Otero
@brief Caso de uso de registro público de clientes (RF-01).

@details Valida y normaliza el correo electrónico, aplica la política de
         contraseñas (15 a 128 caracteres sin alterar contenido), genera el
         hash mediante PasswordHasher y persiste el usuario exclusivamente con
         perfil Role.CUSTOMER y estado is_active=True.

@security Nunca almacena contraseñas en texto plano ni permite elegir el perfil
          de autorización desde el registro público.

@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================

from datetime import datetime, timezone
from uuid import uuid4

from app.identity.application.ports.password_hasher import PasswordHasher
from app.identity.application.ports.user_repository import UserRepository
from app.identity.domain.exceptions import EmailAlreadyExistsError
from app.identity.domain.models import Role, User, validate_email, validate_password


class RegisterCustomer:
    """
    @brief Caso de uso para el alta pública exclusiva de clientes CUSTOMER (RF-01).
    """

    def __init__(self, user_repository: UserRepository, password_hasher: PasswordHasher) -> None:
        self._user_repository = user_repository
        self._password_hasher = password_hasher

    def execute(self, email: str, plain_password: str) -> User:
        """
        @brief Registra un nuevo cliente tras validar invariantes y unicidad de correo.

        @param email Correo electrónico proporcionado por el solicitante.
        @param plain_password Contraseña en texto plano (15 a 128 caracteres).

        @return Entidad User persistida con perfil Role.CUSTOMER.

        @exception InvalidEmailError Si el correo es inválido o excede 255 caracteres.
        @exception InvalidPasswordError Si la contraseña incumple la política vigente.
        @exception EmailAlreadyExistsError Si el correo ya está registrado.
        """
        normalized_email = validate_email(email)
        validated_password = validate_password(plain_password)

        if self._user_repository.get_by_email(normalized_email) is not None:
            raise EmailAlreadyExistsError("El correo electrónico ya se encuentra registrado.")

        password_hash = self._password_hasher.hash(validated_password)
        now = datetime.now(timezone.utc)
        user = User(
            id=uuid4(),
            email=normalized_email,
            password_hash=password_hash,
            role=Role.CUSTOMER,
            created_at=now,
            is_active=True,
            updated_at=now,
        )
        return self._user_repository.add(user)
