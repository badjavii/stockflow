# ============================================================
"""
@file app/orders/adapters/inbound/http/schemas.py
@author Marco Girotto
@brief Esquemas Pydantic de entrada y salida HTTP para el módulo Orders.

@details Define las estructuras de solicitud y respuesta para creación,
         adición de ítems, consulta de pedidos y errores HTTP de Orders.

@see app/orders/adapters/inbound/http/router.py
@see specs/orders/spec.md
"""
# ============================================================

from datetime import datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, Field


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

    id: UUID
    product_id: UUID
    unit_price: Decimal = Field(decimal_places=2)
    tax_rate: Decimal = Field(max_digits=5, decimal_places=4)
    quantity: int

    class Config:
        json_schema_extra = {
            "example": {
                "id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
                "product_id": "550e8400-e29b-41d4-a716-446655440000",
                "unit_price": "10.00",
                "tax_rate": "0.1600",
                "quantity": 2,
            }
        }


class OrderResponse(BaseModel):
    """
    @brief Representación HTTP completa de un pedido y sus líneas asociadas.
    """

    id: UUID
    customer_id: UUID
    status: OrderStatusEnum
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemResponse]

    class Config:
        json_schema_extra = {
            "example": {
                "id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
                "customer_id": "550e8400-e29b-41d4-a716-446655440000",
                "status": "CONFIRMED",
                "created_at": "2024-01-15T10:00:00Z",
                "updated_at": "2024-01-15T10:05:00Z",
                "items": [],
            }
        }


class CreateOrderRequest(BaseModel):
    """
    @brief Solicitud para creación de un pedido vacío (identidad obtenida de autenticación).
    """


class AddItemRequest(BaseModel):
    """
    @brief Carga útil HTTP para incorporar una línea de producto a un pedido DRAFT.
    """

    product_id: UUID
    quantity: int
    unit_price: Decimal = Field(decimal_places=2)
    tax_rate: Decimal = Field(max_digits=5, decimal_places=4)

    class Config:
        json_schema_extra = {
            "example": {
                "product_id": "550e8400-e29b-41d4-a716-446655440000",
                "quantity": 2,
                "unit_price": "10.00",
                "tax_rate": "0.1600",
            }
        }


class ErrorResponse(BaseModel):
    """
    @brief Estructura estándar de respuesta de error HTTP del módulo Orders.
    """

    detail: str

    class Config:
        json_schema_extra = {"example": {"detail": "Order not found"}}
