# ============================================================
"""
@file app/identity/adapters/inbound/error_handlers.py
@author Javier Otero
@brief Mapeo HTTP y sanitización de errores para Identity & Access (T-ID-05).

@details Traduce excepciones del dominio de Identity mediante mensajes públicos
         fijos, añade cabecera WWW-Authenticate: Bearer en errores 401,
         sanitiza RequestValidationError e interpone SanitizedExceptionMiddleware
         entre ServerErrorMiddleware y ExceptionMiddleware para conservar
         diagnósticos seguros sin exponer secretos, hashes, tokens ni URLs en
         respuestas HTTP, logs de aplicación ni trazas de Uvicorn.

@security Nunca devuelve exc.errors() sin filtrar, exc.body, str(exc) dinámico
          ni nombres de campos extra controlados por el cliente.

@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================

import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.identity.domain.exceptions import (
    EmailAlreadyExistsError,
    IdentityError,
    InactiveUserError,
    InsufficientPermissionsError,
    InvalidCredentialsError,
    InvalidEmailError,
    InvalidPasswordError,
    InvalidTokenError,
    RoleMismatchError,
    UserNotFoundError,
)


# ============================================================
# Tablas de sanitización y traducción HTTP
# ============================================================

## @brief Logger dedicado a diagnósticos sanitizados sin exposición de secretos.
_logger = logging.getLogger("stockflow.identity.http")

## @brief Nombres de ubicación seguros permitidos en detalles de validación HTTP 422.
_SAFE_VALIDATION_LOC_SEGMENTS = frozenset(
    {
        "body",
        "query",
        "path",
        "header",
        "email",
        "password",
        "username",
        "grant_type",
        "scope",
        "client_id",
        "client_secret",
        "product_id",
        "quantity",
        "order_id",
        "name",
        "description",
        "price",
        "stock",
    }
)

## @brief Mensajes fijos por tipo de error Pydantic para no reflejar entradas ni contexto.
_SAFE_VALIDATION_MESSAGES: dict[str, str] = {
    "missing": "Campo obligatorio.",
    "extra_forbidden": "Campo adicional no permitido.",
    "string_type": "El valor debe ser una cadena de texto.",
    "json_invalid": "El cuerpo JSON de la solicitud es inválido.",
    "value_error": "Valor de entrada inválido.",
}

## @brief Mensajes públicos fijos asociados por clase de excepción controlada de Identity.
_PUBLIC_IDENTITY_ERROR_MESSAGES: dict[type[IdentityError], str] = {
    InvalidEmailError: "Formato o longitud de correo electrónico inválido.",
    InvalidPasswordError: "La contraseña debe tener entre 15 y 128 caracteres válidos.",
    EmailAlreadyExistsError: "El correo electrónico ya se encuentra registrado.",
    InvalidCredentialsError: "Credenciales de acceso inválidas.",
    InvalidTokenError: "Token de acceso inválido o expirado.",
    UserNotFoundError: "No fue posible validar la identidad autenticada.",
    InactiveUserError: "No fue posible validar la identidad autenticada.",
    RoleMismatchError: "No fue posible validar la identidad autenticada.",
    InsufficientPermissionsError: "No posee permisos suficientes para esta operación.",
}

## @brief Clases de excepción traducidas a HTTP 401 Unauthorized con WWW-Authenticate: Bearer.
_UNAUTHORIZED_ERRORS = (
    InvalidCredentialsError,
    InvalidTokenError,
    UserNotFoundError,
    InactiveUserError,
    RoleMismatchError,
)

## @brief Respuesta genérica ante fallos inesperados de infraestructura.
_INTERNAL_ERROR_DETAIL = {"detail": "Error interno del servidor."}

## @brief Métodos HTTP estándar permitidos en diagnósticos sanitizados.
_SAFE_HTTP_METHODS = frozenset({"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"})


def _resolve_safe_operation(scope: Scope) -> tuple[str, str]:
    """
    @brief Obtiene método y plantilla de ruta sin registrar rutas crudas del cliente.

    @param scope Diccionario ASGI de la petición HTTP.

    @return Tupla (método_seguro, plantilla_de_ruta_o_marcador).
    """
    method = scope.get("method")
    safe_method = str(method) if method in _SAFE_HTTP_METHODS else "HTTP"
    route = scope.get("route")
    route_template = getattr(route, "path", None) or getattr(route, "name", None)
    safe_route = str(route_template) if route_template else "<unmatched>"
    return safe_method, safe_route


class SanitizedServerError(RuntimeError):
    """
    @brief Excepción sanitizada propagada hacia ServerErrorMiddleware sin causa original.

    @details Conserva el tipo del error inesperado para diagnóstico en servidor y
             pruebas estrictas, rompiendo el encadenamiento con cualquier mensaje
             crudo que pudiera contener credenciales o URLs de conexión.
    """


class SanitizedExceptionMiddleware:
    """
    @brief Middleware ASGI que sanitiza errores inesperados antes de ServerErrorMiddleware.
    """

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        try:
            await self._app(scope, receive, send)
        except Exception as exc:
            exc_type = type(exc).__name__
            safe_method, safe_route = _resolve_safe_operation(scope)
            _logger.error(
                "Error inesperado de infraestructura (%s) en %s %s",
                exc_type,
                safe_method,
                safe_route,
            )
            raise SanitizedServerError(
                f"Error inesperado de infraestructura ({exc_type})."
            ) from None


def sanitize_validation_errors(exc: RequestValidationError) -> list[dict[str, object]]:
    """
    @brief Sanitiza errores de RequestValidationError omitiendo entradas y claves cliente.

    @param exc Excepción de validación emitida por FastAPI/Pydantic.

    @return Lista de errores con loc seguro, mensaje genérico y tipo normalizado.

    @security Elimina input, ctx, url y oculta los nombres de campos extra prohibidos.
    """
    sanitized: list[dict[str, object]] = []
    for err in exc.errors():
        err_type = str(err.get("type", "validation_error"))
        if err_type == "extra_forbidden":
            safe_loc = ["body"]
        else:
            raw_loc = err.get("loc", ())
            safe_loc = [
                str(part) if str(part) in _SAFE_VALIDATION_LOC_SEGMENTS else "field"
                for part in raw_loc
            ]
        sanitized.append(
            {
                "loc": safe_loc,
                "msg": _SAFE_VALIDATION_MESSAGES.get(err_type, "Valor de entrada inválido."),
                "type": err_type,
            }
        )
    return sanitized


def _translate_identity_error(exc: IdentityError) -> JSONResponse:
    """Traduce una IdentityError controlada usando mensajes públicos fijos."""
    public_message = _PUBLIC_IDENTITY_ERROR_MESSAGES.get(type(exc))
    if isinstance(exc, (InvalidEmailError, InvalidPasswordError)):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": public_message or "Datos de entrada inválidos."},
        )
    if isinstance(exc, EmailAlreadyExistsError):
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": public_message or "Conflicto de unicidad."},
        )
    if isinstance(exc, _UNAUTHORIZED_ERRORS):
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"detail": public_message or "No autorizado."},
            headers={"WWW-Authenticate": "Bearer"},
        )
    if isinstance(exc, InsufficientPermissionsError):
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"detail": public_message or "Permisos insuficientes."},
        )
    _logger.error("Error de persistencia no recuperable en Identity (%s)", type(exc).__name__)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=_INTERNAL_ERROR_DETAIL,
    )


def register_identity_error_handlers(app: FastAPI) -> None:
    """
    @brief Registra en FastAPI los manejadores y middleware sanitizador de errores.

    @param app Instancia FastAPI sobre la cual registrar los manejadores.
    """
    app.add_middleware(SanitizedExceptionMiddleware)

    @app.exception_handler(IdentityError)
    async def handle_identity_error(_request: Request, exc: IdentityError) -> JSONResponse:
        return _translate_identity_error(exc)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": sanitize_validation_errors(exc)},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_INTERNAL_ERROR_DETAIL,
        )
