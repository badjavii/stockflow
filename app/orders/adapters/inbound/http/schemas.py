"""Schemas Pydantic para la API de pedidos."""
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field
from enum import Enum


class OrderStatusEnum(str, Enum):
    DRAFT = "DRAFT"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


class OrderItemResponse(BaseModel):
    """Representa un item de pedido en la respuesta."""

    id: UUID
    product_id: UUID
    unit_price: Decimal = Field(decimal_places=2)
    tax_rate: Decimal = Field(max_digits=5, decimal_places=4)
    quantity: int

    class Config:
        json_schema_extra = {"example": {
            "id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
            "product_id": "550e8400-e29b-41d4-a716-446655440000",
            "unit_price": "10.00",
            "tax_rate": "0.1600",
            "quantity": 2
        }}


class OrderResponse(BaseModel):
    """Representa un pedido en la respuesta."""

    id: UUID
    customer_id: UUID
    status: OrderStatusEnum
    created_at: datetime
    updated_at: datetime
    items: list[OrderItemResponse]

    class Config:
        json_schema_extra = {"example": {
            "id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
            "customer_id": "550e8400-e29b-41d4-a716-446655440000",
            "status": "CONFIRMED",
            "created_at": "2024-01-15T10:00:00Z",
            "updated_at": "2024-01-15T10:05:00Z",
            "items": []
        }}


class CreateOrderRequest(BaseModel):
    """Solicitud para crear un pedido."""

    # No fields needed - customer_id comes from auth


class AddItemRequest(BaseModel):
    """Solicitud para agregar un ítem a un pedido."""

    product_id: UUID
    quantity: int
    unit_price: Decimal = Field(decimal_places=2)
    tax_rate: Decimal = Field(max_digits=5, decimal_places=4)

    class Config:
        json_schema_extra = {"example": {
            "product_id": "550e8400-e29b-41d4-a716-446655440000",
            "quantity": 2,
            "unit_price": "10.00",
            "tax_rate": "0.1600"
        }}


class ErrorResponse(BaseModel):
    """Representa un error en la respuesta."""

    detail: str

    class Config:
        json_schema_extra = {"example": {"detail": "Order not found"}}