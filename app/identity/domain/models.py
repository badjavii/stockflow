# ============================================================
"""
@file app/identity/domain/models.py
@author Javier Otero
@brief Entidades, enumeraciones, validadores e invariantes de Identity & Access.

@details Define el modelo puro del dominio de identidad: perfiles exclusivos
         ADMIN y CUSTOMER, la entidad User, el objeto inmutable
         AuthenticatedUser y las reglas independientes de normalización de
         correo y política de contraseñas en texto plano.

@security La entidad User almacena únicamente password_hash y lo excluye de
          representaciones textuales (repr/str). La política de contraseñas
          se valida de forma independiente sobre texto plano sin alterar
          el contenido recibido.

@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import re
from uuid import UUID

from app.identity.domain.exceptions import InvalidEmailError, InvalidPasswordError


# ============================================================
# Constantes de invariantes del dominio
# ============================================================

## @brief Longitud máxima de correo electrónico admitida por la tabla users.
EMAIL_MAX_LENGTH = 255

## @brief Longitud mínima permitida para contraseñas en texto plano (RF-ID-01, RF-ID-02).
MIN_PASSWORD_LENGTH = 15

## @brief Longitud máxima permitida para contraseñas en texto plano.
MAX_PASSWORD_LENGTH = 128

## @brief Patrón sintáctico de caracteres válidos en la parte local del correo.
_EMAIL_LOCAL_PATTERN = re.compile(r"^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+$")

## @brief Patrón sintáctico de caracteres válidos en cada etiqueta del dominio.
_EMAIL_LABEL_PATTERN = re.compile(r"^[a-z0-9-]+$")


# ============================================================
# Enumeraciones y validadores de credenciales
# ============================================================


class Role(str, Enum):
    """
    @brief Perfiles exclusivos de autorización admitidos en StockFlow (RT-03).

    @details Restringe el sistema únicamente a ADMIN y CUSTOMER, sin roles
             adicionales ni jerarquías implícitas.
    """

    ADMIN = "ADMIN"
    CUSTOMER = "CUSTOMER"


def normalize_email(email: str) -> str:
    """
    @brief Normaliza un correo electrónico eliminando espacios extremos y pasando a minúsculas.

    @param email Correo electrónico recibido.

    @return Correo normalizado mediante strip().lower().

    @exception InvalidEmailError Si el valor proporcionado no es una cadena.
    """
    if not isinstance(email, str):
        raise InvalidEmailError("El correo electrónico debe ser una cadena válida.")
    return email.strip().lower()


def _has_valid_email_syntax(normalized: str) -> bool:
    """Comprueba la estructura sintáctica básica de un correo normalizado."""
    local, sep, domain = normalized.partition("@")
    if not sep or not local or not domain or "@" in domain:
        return False
    if local.startswith(".") or local.endswith(".") or ".." in local:
        return False
    if not _EMAIL_LOCAL_PATTERN.match(local):
        return False
    labels = domain.split(".")
    if len(labels) < 2:
        return False
    for label in labels:
        if (
            not label
            or label.startswith("-")
            or label.endswith("-")
            or not _EMAIL_LABEL_PATTERN.match(label)
        ):
            return False
    tld = labels[-1]
    return len(tld) >= 2 and any(char.isalpha() for char in tld)


def _validate_utc_datetime(value: datetime, field_name: str) -> datetime:
    """Verifica que una marca temporal sea datetime consciente de zona horaria UTC."""
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() != timedelta(0):
        raise ValueError(f"{field_name} debe ser una fecha consciente de zona horaria UTC.")
    return value


def validate_email(email: str) -> str:
    """
    @brief Normaliza y valida el correo electrónico del usuario (RN-ID-02).

    @details Aplica normalize_email() y verifica que el resultado no esté vacío,
             cumpla la longitud máxima de 255 caracteres del esquema existente y
             posea estructura sintáctica válida usuario@dominio.extensión.

    @param email Correo electrónico recibido.

    @return Correo electrónico normalizado en minúsculas sin espacios extremos.

    @exception InvalidEmailError Si el valor no es cadena, está vacío, excede
                                 255 caracteres o tiene formato inválido.
    """
    normalized = normalize_email(email)
    if not normalized or len(normalized) > EMAIL_MAX_LENGTH or not _has_valid_email_syntax(normalized):
        raise InvalidEmailError("Formato o longitud de correo electrónico inválido.")

    return normalized


def validate_password(plain_password: str) -> str:
    """
    @brief Valida la política de contraseñas en texto plano sin modificar su contenido.

    @details Exige entre 15 y 128 caracteres y rechaza contraseñas compuestas
             exclusivamente por espacios o separadores en blanco. Conserva el
             texto original intacto (sin aplicar strip()).

    @param plain_password Contraseña en texto plano a validar.

    @return Contraseña original validada sin modificaciones.

    @exception InvalidPasswordError Si no es cadena, incumple el rango 15–128 o
                                    contiene únicamente espacios.

    @security Nunca incluye la contraseña recibida en el mensaje de excepción.
    """
    if not isinstance(plain_password, str):
        raise InvalidPasswordError("La contraseña debe ser una cadena válida.")

    if len(plain_password) < MIN_PASSWORD_LENGTH or len(plain_password) > MAX_PASSWORD_LENGTH:
        raise InvalidPasswordError("La contraseña debe tener entre 15 y 128 caracteres.")

    if plain_password.strip() == "":
        raise InvalidPasswordError("La contraseña no puede estar compuesta exclusivamente por espacios.")

    return plain_password


# ============================================================
# Entidades y contratos de identidad
# ============================================================


@dataclass
class User:
    """
    @brief Entidad principal del dominio que representa una cuenta de usuario.

    @details Modela la identidad persistente identificada por UUID, correo
             normalizado único, hash de contraseña (password_hash), perfil
             exclusivo (Role) y atributos conservados del esquema existente.

    @security Almacena únicamente password_hash (mapeado a hashed_password en
              persistencia) y lo oculta de repr() para evitar exposición.

    @see specs/identity/spec.md
    """

    id: UUID
    email: str
    password_hash: str = field(repr=False)
    role: Role
    created_at: datetime
    is_active: bool = True
    full_name: str | None = None
    updated_at: datetime | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.id, UUID):
            raise ValueError("El identificador de usuario debe ser un UUID válido.")
        self.email = validate_email(self.email)
        if not isinstance(self.password_hash, str) or self.password_hash.strip() == "":
            raise ValueError("El hash de contraseña almacenado no puede estar vacío.")
        if not isinstance(self.role, Role):
            raise ValueError("El perfil de usuario debe corresponder a Role.ADMIN o Role.CUSTOMER.")
        _validate_utc_datetime(self.created_at, "created_at")
        if self.updated_at is not None:
            _validate_utc_datetime(self.updated_at, "updated_at")
        if not isinstance(self.is_active, bool):
            raise TypeError("El indicador is_active debe ser booleano.")


@dataclass(frozen=True, slots=True)
class AuthenticatedUser:
    """
    @brief Identidad autenticada inmutable expuesta a los módulos consumidores.

    @details Contiene únicamente el UUID verificado y el perfil vigente del
             usuario para aplicar controles de rol y propiedad sin exponer
             credenciales ni detalles internos de persistencia (RF-04, RN-07, RN-08).

    @see specs/identity/plan.md
    """

    user_id: UUID
    role: Role

    def __post_init__(self) -> None:
        if not isinstance(self.user_id, UUID):
            raise ValueError("user_id debe ser un UUID válido.")
        if not isinstance(self.role, Role):
            raise ValueError("role debe ser un miembro válido de Role.")
