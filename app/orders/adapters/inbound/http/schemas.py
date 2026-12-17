# ============================================================
"""
@file app/orders/adapters/inbound/http/schemas.py
@author Marco Girotto, Javier Otero
@brief Esquemas Pydantic de entrada y salida HTTP para el módulo Orders.

@details Define las estructuras de solicitud y respuesta para creación,
         adición de ítems con precio autoritativo de catálogo, consulta de
         pedidos y errores HTTP de Orders.

@see app/orders/adapters/inbound/http/router.py
@see specs/orders/spec.md
@see specs/integration/spec.md
"""
# ============================================================

from datetime import datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


# ============================================================
# Enumeraciones y contratos HTTP de Orders
# ============================================================


class OrderStatusEnum(str, Enum):
    """
    @brief Valores de estado serializados en las respuestas HTTP de pedidos.
    """

    DRAFT = "DRAFT"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


class OrderItemResponse(BaseModel):
    """
    @brief Representación HTTP de una línea individual de pedido.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
                "product_id": "550e8400-e29b-41d4-a716-446655440000",
                "unit_price": "10.00",
                "tax_rate": "0.0000",
                "quantity": 2,
            }
        }
    )

    id: UUID
    product_id: UUID
    unit_price: Decimal = Field(decimal_places=2)
    tax_rate: Decimal = Field(max_digits=5, decimal_places=4)
    quantity: int


class OrderResponse(BaseModel):
    """
    @brief Representación HTTP completa de un pedido, su total y sus líneas asociadas.
    """

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
                "customer_id": "550e8400-e29b-41d4-a716-446655440000",
                "status": "CONFIRMED",
                "created_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:05:00Z",
                "total": "20.00",
                "items": [],
            }
        }
    )

    id: UUID
    customer_id: UUID
    status: OrderStatusEnum
    created_at: datetime
    updated_at: datetime
    total: Decimal = Field(decimal_places=2)
    items: list[OrderItemResponse]


class CreateOrderRequest(BaseModel):
    """
    @brief Solicitud para creación de un pedido vacío (identidad obtenida de autenticación).
    """


class AddItemRequest(BaseModel):
    """
    @brief Carga útil HTTP estricta para incorporar una línea de producto a un pedido DRAFT.
    """

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "example": {
                "product_id": "550e8400-e29b-41d4-a716-446655440000",
                "quantity": 2,
            }
        },
    )

    product_id: UUID
    quantity: int = Field(strict=True, ge=-2_147_483_648, le=2_147_483_647)


class ErrorResponse(BaseModel):
    """
    @brief Estructura estándar de respuesta de error HTTP del módulo Orders.
    """

    model_config = ConfigDict(json_schema_extra={"example": {"detail": "Order not found"}})

    detail: str
