# ============================================================
"""
@file app/inventory/adapters/inbound/http/schemas.py
@author Gustavo Morales
@brief Contratos HTTP del catálogo.
@details Mantiene los límites de representación de PostgreSQL.
@see specs/inventory/RN-08/spec.md
"""
# ============================================================

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ProductInput(BaseModel):
    """
    @brief Datos aceptados para el alta.
    @details El rol y el UUID quedan fuera del cuerpo autorizado.
    """

    name: str
    description: str | None = None
    price: Decimal = Field(max_digits=12, decimal_places=2, allow_inf_nan=False)
    stock: int = Field(strict=True, ge=0, le=2_147_483_647)


class ProductResponse(ProductInput):
    """
    @brief Proyección de producto para ambos perfiles.
    @details Incluye el saldo exacto y la identidad persistente.
    """

    model_config = ConfigDict(from_attributes=True)
    id: UUID
