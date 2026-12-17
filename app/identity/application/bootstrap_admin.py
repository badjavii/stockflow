# ============================================================
"""
@file app/identity/application/bootstrap_admin.py
@author Javier Otero
@brief Caso de uso de inicialización idempotente del ADMIN inicial (RF-02).

@details Valida ADMIN_EMAIL y ADMIN_PASSWORD desde configuración, crea el
         administrador inicial si no existe ninguno, mantiene idempotencia sin
         restablecer contraseñas cuando ya existe, rechaza colisiones con
         CUSTOMER o cambios de correo administrativo, informa cuentas ADMIN
         inactivas sin reactivarlas y recupera conflictos concurrentes de
         inserción reconsultando el estado persistido.

@security Nunca expone ADMIN_PASSWORD ni hashes en excepciones o retornos.

@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================

from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4

from app.identity.application.ports.password_hasher import PasswordHasher
from app.identity.application.ports.user_repository import UserRepository
from app.identity.domain.exceptions import (
    AdminBootstrapConfigError,
    AdminBootstrapConflictError,
    EmailAlreadyExistsError,
    InactiveUserError,
    InvalidEmailError,
    InvalidPasswordError,
)
from app.identity.domain.models import Role, User, validate_email, validate_password


@dataclass(frozen=True, slots=True)
class BootstrapAdminResult:
    """
    @brief Resultado del caso de uso BootstrapAdmin.
    """

    user: User
    created: bool


def _resolve_existing_admin(existing: User) -> BootstrapAdminResult:
    """Evalúa un usuario existente encontrado por ADMIN_EMAIL sin alterarlo."""
    if existing.role is not Role.ADMIN:
        raise AdminBootstrapConflictError(
            "El correo administrativo configurado pertenece a una cuenta CUSTOMER existente."
        )
    if not existing.is_active:
        raise InactiveUserError(
            "La cuenta ADMIN configurada existe pero se encuentra inactiva; no se reactivó."
        )
    return BootstrapAdminResult(user=existing, created=False)


class BootstrapAdmin:
    """
    @brief Caso de uso para inicializar idempotente y seguramente el usuario ADMIN (RF-02).
    """

    def __init__(self, user_repository: UserRepository, password_hasher: PasswordHasher) -> None:
        self._user_repository = user_repository
        self._password_hasher = password_hasher

    def execute(self, admin_email: str | None, admin_password: str | None) -> BootstrapAdminResult:
        """
        @brief Ejecuta la inicialización del usuario ADMIN a partir de credenciales de entorno.

        @param admin_email Correo del administrador definido en ADMIN_EMAIL.
        @param admin_password Contraseña del administrador definida en ADMIN_PASSWORD.

        @return BootstrapAdminResult indicando el usuario y si fue recién creado.

        @exception AdminBootstrapConfigError Si faltan credenciales o incumplen las reglas.
        @exception AdminBootstrapConflictError Si existe un CUSTOMER con ese correo o ya
                                             existe otro ADMIN con un correo distinto.
        @exception InactiveUserError Si el ADMIN existente está inactivo.
        @exception IdentityPersistenceError Si ocurre otro fallo inesperado de integridad.
        """
        if admin_email is None or admin_password is None:
            raise AdminBootstrapConfigError(
                "ADMIN_EMAIL y ADMIN_PASSWORD deben estar configurados."
            )

        try:
            normalized_email = validate_email(admin_email)
        except InvalidEmailError:
            raise AdminBootstrapConfigError("ADMIN_EMAIL tiene un formato inválido.") from None

        try:
            validated_password = validate_password(admin_password)
        except InvalidPasswordError:
            raise AdminBootstrapConfigError(
                "ADMIN_PASSWORD no cumple la política de 15 a 128 caracteres."
            ) from None

        # --------------------------------------------------------
        # Verificación previa del estado persistido
        # --------------------------------------------------------

        existing = self._user_repository.get_by_email(normalized_email)
        if existing is not None:
            return _resolve_existing_admin(existing)

        if self._user_repository.exists_by_role(Role.ADMIN):
            # Reconsulta ante posible creación concurrente del mismo ADMIN entre ambas lecturas.
            rechecked = self._user_repository.get_by_email(normalized_email)
            if rechecked is not None:
                return _resolve_existing_admin(rechecked)
            raise AdminBootstrapConflictError(
                "Ya existe un usuario ADMIN registrado con otro correo."
            )

        # --------------------------------------------------------
        # Inserción controlada y recuperación ante concurrencia
        # --------------------------------------------------------

        now = datetime.now(timezone.utc)
        new_admin = User(
            id=uuid4(),
            email=normalized_email,
            password_hash=self._password_hasher.hash(validated_password),
            role=Role.ADMIN,
            created_at=now,
            is_active=True,
            updated_at=now,
        )

        try:
            created = self._user_repository.add(new_admin)
        except (EmailAlreadyExistsError, AdminBootstrapConflictError):
            concurrent_user = self._user_repository.get_by_email(normalized_email)
            if concurrent_user is not None:
                return _resolve_existing_admin(concurrent_user)
            raise AdminBootstrapConflictError(
                "Ya existe un usuario ADMIN registrado por una ejecución concurrente."
            ) from None

        return BootstrapAdminResult(user=created, created=True)
