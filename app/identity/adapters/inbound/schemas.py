# ============================================================
"""
@file app/identity/adapters/inbound/schemas.py
@author Javier Otero
@brief Esquemas Pydantic estrictos para entrada y salida HTTP de Identity (T-ID-05).

@security Protege el campo password en RegisterRequest mediante SecretStr para
          impedir su exposición accidental en repr(), str() o trazas manteniendo
          su contenido exacto al extraerlo internamente.

@see specs/identity/spec.md
@see specs/identity/plan.md
"""
# ============================================================

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, SecretStr

from app.identity.domain.models import Role


class RegisterRequest(BaseModel):
    """
    @brief Esquema estricto de registro público de clientes (POST /auth/register).
    """

    model_config = ConfigDict(extra="forbid")

    email: str
    password: SecretStr


class RegisterResponse(BaseModel):
    """
    @brief Respuesta pública tras registro exitoso de un cliente (HTTP 201).
    """

    id: UUID
    email: str
    role: Role
    created_at: datetime


class TokenResponse(BaseModel):
    """
    @brief Respuesta estándar OAuth2 Bearer ante autenticación exitosa (HTTP 200).
    """

    access_token: str
    token_type: str = "bearer"
