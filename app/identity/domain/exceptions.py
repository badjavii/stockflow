# ============================================================
"""
@file app/identity/domain/exceptions.py
@author Javier Otero
@brief Excepciones de dominio del módulo Identity & Access.

@details Define la jerarquía de errores de negocio e invariantes del
         núcleo de identidad, sin dependencias de HTTP ni persistencia.

@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================


class IdentityError(Exception):
    """
    @brief Excepción base del dominio de Identity & Access.
    """


class InvalidEmailError(IdentityError):
    """
    @brief Se lanza cuando el correo electrónico incumple el formato o longitud permitida.
    """


class InvalidPasswordError(IdentityError):
    """
    @brief Se lanza cuando una contraseña incumple la política de seguridad vigente.
    """


class EmailAlreadyExistsError(IdentityError):
    """
    @brief Se lanza cuando se intenta registrar un correo ya existente.
    """


class InvalidCredentialsError(IdentityError):
    """
    @brief Se lanza ante credenciales inválidas o cuenta no habilitada para autenticarse.
    """


class InvalidTokenError(IdentityError):
    """
    @brief Se lanza cuando el token de acceso es inválido, expirado o incompleto.
    """


class UserNotFoundError(IdentityError):
    """
    @brief Se lanza cuando el usuario referenciado por un token no existe en persistencia.
    """


class InactiveUserError(IdentityError):
    """
    @brief Se lanza cuando una cuenta inactiva intenta acceder a operaciones protegidas.
    """


class RoleMismatchError(IdentityError):
    """
    @brief Se lanza cuando el perfil del token difiere del perfil vigente en persistencia.
    """


class InsufficientPermissionsError(IdentityError):
    """
    @brief Se lanza cuando el perfil autenticado carece de permisos para la operación.
    """


class AdminBootstrapConfigError(IdentityError):
    """
    @brief Se lanza cuando faltan o son inválidas las variables del bootstrap administrativo.
    """


class AdminBootstrapConflictError(IdentityError):
    """
    @brief Se lanza ante conflicto de rol o duplicidad en la inicialización de ADMIN.
    """


class IdentityPersistenceError(IdentityError):
    """
    @brief Se lanza ante errores de persistencia ajenos a unicidad de correo o ADMIN.
    """
