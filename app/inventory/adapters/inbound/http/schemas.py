# ============================================================
"""
@file app/inventory/adapters/inbound/http/schemas.py
@author Gustavo Morales, Javier Otero
@brief Contratos HTTP del catálogo.
@details Mantiene los límites de representación de PostgreSQL y precios válidos.
@see specs/inventory/RN-08/spec.md
@see specs/integration/spec.md
"""
# ============================================================

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProductInput(BaseModel):
    """
    @brief Datos aceptados para el alta.
    @details El rol y el UUID quedan fuera del cuerpo autorizado.
    """

    name: str = Field(min_length=1)
    description: str | None = None
    price: Decimal = Field(gt=Decimal("0"), max_digits=12, decimal_places=2, allow_inf_nan=False)
    stock: int = Field(strict=True, ge=0, le=2_147_483_647)

    @field_validator("name")
    @classmethod
    def _validate_non_blank_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Product name cannot be blank")
        return value


class ProductResponse(ProductInput):
    """
    @brief Proyección de producto para ambos perfiles.
    @details Incluye el saldo exacto y la identidad persistente.
    """

    model_config = ConfigDict(from_attributes=True)
    id: UUID
