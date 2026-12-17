# ============================================================
"""
@file app/identity/adapters/outbound/jwt_token_service.py
@author Javier Otero
@brief Adaptador PyJWT (HS256) del puerto TokenService.

@details Emite y valida tokens JWT firmados exclusivamente con HS256,
         exigiendo una clave secreta de al menos 32 bytes y verificando la
         presencia, tipo y coherencia de los claims sub, role, iat y exp.

@security No expone la clave secreta ni tokens recibidos en mensajes de error
          ni representaciones textuales; la validación de 32 bytes comprueba
          longitud mínima y no mide entropía.

@see app/identity/application/ports/token_service.py
@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================

from collections.abc import Callable
from datetime import datetime, timedelta, timezone
import math
from uuid import UUID

import jwt

from app.identity.application.ports.token_service import TokenPayload
from app.identity.domain.exceptions import InvalidTokenError
from app.identity.domain.models import Role
from app.infrastructure.config import (
    DEFAULT_JWT_EXPIRE_MINUTES,
    MIN_JWT_SECRET_BYTES,
    REQUIRED_JWT_ALGORITHM,
)


# ============================================================
# Utilidades internas de tiempo y claims numéricos
# ============================================================


def _utc_now() -> datetime:
    """Devuelve la fecha y hora actual consciente de zona horaria UTC."""
    return datetime.now(timezone.utc)


def _parse_numeric_date(value: object) -> float:
    """Valida un claim NumericDate positivo finito sin aceptar booleanos ni desbordamientos."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InvalidTokenError("Token de acceso inválido o expirado.")
    try:
        numeric = float(value)
    except OverflowError:
        raise InvalidTokenError("Token de acceso inválido o expirado.") from None
    if not math.isfinite(numeric) or numeric <= 0:
        raise InvalidTokenError("Token de acceso inválido o expirado.")
    return numeric


# ============================================================
# Adaptador PyJWT del puerto TokenService
# ============================================================


class PyJWTTokenService:
    """
    @brief Implementación HS256 del puerto TokenService mediante PyJWT (RF-03, RT-03).

    @details El parámetro opcional clock controla la marca temporal utilizada
             al emitir tokens en create_access_token() y añade comprobaciones
             deterministas en decode_access_token() (exp > iat, iat <= now y
             exp > now) sin desactivar las validaciones internas de PyJWT
             (verify_signature, verify_exp y verify_iat), las cuales evalúan
             además la hora UTC del sistema.
    """

    def __init__(
        self,
        secret_key: str,
        *,
        algorithm: str = REQUIRED_JWT_ALGORITHM,
        expire_minutes: int = DEFAULT_JWT_EXPIRE_MINUTES,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if not isinstance(secret_key, str) or len(secret_key.encode("utf-8")) < MIN_JWT_SECRET_BYTES:
            raise ValueError("La clave secreta JWT debe tener al menos 32 bytes de longitud.")
        if algorithm != REQUIRED_JWT_ALGORITHM:
            raise ValueError("El único algoritmo JWT admitido es HS256.")
        if isinstance(expire_minutes, bool) or not isinstance(expire_minutes, int) or expire_minutes <= 0:
            raise ValueError("La duración del token debe ser un entero positivo de minutos.")
        try:
            timedelta(minutes=expire_minutes)
        except OverflowError:
            raise ValueError("La duración del token excede el rango soportado.") from None

        self._secret_key = secret_key
        self._expire_minutes = expire_minutes
        self._clock = clock or _utc_now

    def __repr__(self) -> str:
        return (
            f"PyJWTTokenService(algorithm={REQUIRED_JWT_ALGORITHM!r}, "
            f"expire_minutes={self._expire_minutes})"
        )

    def _now_utc(self) -> datetime:
        """Obtiene el instante actual desde el reloj configurado verificando UTC."""
        now = self._clock()
        if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() != timedelta(0):
            raise ValueError("El reloj del servicio JWT debe retornar datetime en UTC.")
        return now

    def create_access_token(self, user_id: UUID, role: Role) -> str:
        """
        @brief Emite un token JWT firmado con HS256 para el usuario autenticado.

        @param user_id Identificador UUID del usuario.
        @param role Perfil de autorización del usuario.
        @return Token JWT serializado con claims sub, role, iat y exp en NumericDate UTC.
        @exception ValueError Si user_id o role no corresponden a los tipos esperados.
        @security Nunca registra ni expone la clave secreta fuera del proceso de firma.
        """
        if not isinstance(user_id, UUID):
            raise ValueError("user_id debe ser un UUID válido.")
        if not isinstance(role, Role):
            raise ValueError("role debe ser un miembro válido de Role.")

        now = self._now_utc()
        iat = int(now.timestamp())
        exp = int((now + timedelta(minutes=self._expire_minutes)).timestamp())
        payload = {
            "sub": str(user_id),
            "role": role.value,
            "iat": iat,
            "exp": exp,
        }
        return jwt.encode(payload, self._secret_key, algorithm=REQUIRED_JWT_ALGORITHM)

    def decode_access_token(self, token: str) -> TokenPayload:
        """
        @brief Valida firma HS256, vigencia temporal y estructura obligatoria del JWT.

        @param token Token Bearer serializado.
        @return TokenPayload con UUID y perfil validados.
        @exception InvalidTokenError Si el token es inválido, manipulado, expirado o incompleto.
        @security Nunca incluye el token recibido ni la clave secreta en la excepción.
        """
        if not isinstance(token, str) or not token.strip():
            raise InvalidTokenError("Token de acceso inválido o expirado.")

        try:
            claims = jwt.decode(
                token,
                self._secret_key,
                algorithms=[REQUIRED_JWT_ALGORITHM],
                options={
                    "require": ["sub", "role", "iat", "exp"],
                    "verify_signature": True,
                    "verify_exp": True,
                    "verify_iat": True,
                },
            )
            iat = _parse_numeric_date(claims.get("iat"))
            exp = _parse_numeric_date(claims.get("exp"))
            now_ts = self._now_utc().timestamp()
            if exp <= iat or iat > now_ts or exp <= now_ts:
                raise InvalidTokenError("Token de acceso inválido o expirado.")

            raw_sub = claims.get("sub")
            raw_role = claims.get("role")
            if not isinstance(raw_sub, str) or not isinstance(raw_role, str):
                raise InvalidTokenError("Token de acceso inválido o expirado.")

            user_id = UUID(raw_sub)
            role = Role(raw_role)
            return TokenPayload(user_id=user_id, role=role)
        except InvalidTokenError:
            raise
        except (jwt.PyJWTError, ValueError, TypeError, OverflowError):
            raise InvalidTokenError("Token de acceso inválido o expirado.") from None
