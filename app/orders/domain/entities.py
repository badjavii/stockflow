# ============================================================
"""
@file app/orders/domain/entities.py
@author Marco Girotto
@brief Entidades de dominio y reglas de cálculo/transición de pedidos.

@details Implementa OrderStatus, OrderItem y el agregado Order sin
         dependencias de FastAPI ni de SQLAlchemy (RNF-06), encapsulando el
         cálculo decimal por snapshots (RN-06), la validación de cantidad
         positiva (RN-01) y las transiciones de confirmación (RN-02, RN-05).

@see specs/orders/spec.md
@see specs/requirements.md
"""
# ============================================================

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from typing import List
from uuid import UUID

from app.orders.domain.exceptions import (
    AlreadyConfirmedOrderError,
    EmptyOrderError,
    InvalidQuantityError,
)


# ============================================================
# Estados y entidades del agregado de pedidos
# ============================================================


class OrderStatus(str, Enum):
    """
    @brief Estados válidos del ciclo de vida de un pedido en StockFlow.
    """

    DRAFT = "DRAFT"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


@dataclass
class OrderItem:
    """
    @brief Línea individual de pedido con snapshots de precio e impuesto (RN-01, RN-06).

    @details Normaliza unit_price a 2 decimales y tax_rate a 4 decimales mediante
             ROUND_HALF_UP y exige una cantidad estrictamente positiva.
    """

    id: UUID
    product_id: UUID
    unit_price: Decimal
    tax_rate: Decimal
    quantity: int

    def __post_init__(self) -> None:
        """
        @brief Valida la cantidad positiva y normaliza las escalas decimales del ítem.

        @exception InvalidQuantityError Si quantity es menor o igual a cero (RN-01).
        """
        if self.quantity <= 0:
            raise InvalidQuantityError("Quantity must be greater than zero")
        self.unit_price = self.unit_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        self.tax_rate = self.tax_rate.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    def calculate_subtotal(self) -> Decimal:
        """
        @brief Calcula el subtotal de la línea antes de impuestos (RN-06).

        @return Importe unit_price * quantity redondeado a 2 decimales.
        """
        return (self.unit_price * self.quantity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def calculate_tax(self) -> Decimal:
        """
        @brief Calcula el impuesto de la línea a partir de su subtotal y tasa snapshot (RN-06).

        @return Importe del impuesto redondeado a 2 decimales.
        """
        return (self.calculate_subtotal() * self.tax_rate).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    def calculate_total(self) -> Decimal:
        """
        @brief Calcula el importe total de la línea incluyendo impuestos (RN-06).

        @return Suma de subtotal e impuesto redondeada a 2 decimales.
        """
        return (self.calculate_subtotal() + self.calculate_tax()).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )


@dataclass
class Order:
    """
    @brief Agregado raíz que modela un pedido de cliente y sus líneas asociadas.

    @details Coordina el cálculo total consolidado y garantiza las invariantes de
             modificación y confirmación sobre el estado DRAFT (RN-02, RN-05, RN-06).
    """

    id: UUID
    customer_id: UUID
    status: OrderStatus
    items: List[OrderItem]
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def calculate_subtotal(self) -> Decimal:
        """
        @brief Suma los subtotales de todas las líneas del pedido (RN-06).

        @return Subtotal consolidado del pedido redondeado a 2 decimales.
        """
        return sum((item.calculate_subtotal() for item in self.items), Decimal("0.00")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    def calculate_tax(self) -> Decimal:
        """
        @brief Suma los impuestos calculados de todas las líneas del pedido (RN-06).

        @return Impuesto total del pedido redondeado a 2 decimales.
        """
        return sum((item.calculate_tax() for item in self.items), Decimal("0.00")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    def calculate_total(self) -> Decimal:
        """
        @brief Calcula el total general del pedido sumando los totales por línea (RN-06).

        @return Total final del pedido redondeado a 2 decimales.
        """
        return sum((item.calculate_total() for item in self.items), Decimal("0.00")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    def confirm(self) -> None:
        """
        @brief Transiciona el pedido de estado DRAFT a CONFIRMED (RN-02, RN-05).

        @exception EmptyOrderError Si el pedido no contiene líneas (RN-02).
        @exception AlreadyConfirmedOrderError Si el estado actual es distinto de DRAFT (RN-05).
        """
        if not self.items:
            raise EmptyOrderError("Cannot confirm an empty order")
        if self.status != OrderStatus.DRAFT:
            raise AlreadyConfirmedOrderError("Order can only be confirmed from DRAFT status")
        self.status = OrderStatus.CONFIRMED
        self.updated_at = datetime.now()

    def add_item(
        self,
        product_id: UUID,
        quantity: int,
        unit_price: Decimal,
        tax_rate: Decimal,
    ) -> None:
        """
        @brief Incorpora una línea o acumula unidades sobre una línea existente en DRAFT.

        @details Si product_id ya existe en el pedido, acumula quantity conservando el
                 snapshot original de precio unitario y tasa de impuesto (RN-01, RN-06).

        @param product_id Identificador UUID del producto a incorporar.
        @param quantity Cantidad positiva de unidades a agregar.
        @param unit_price Precio unitario snapshot cuando se crea una línea nueva.
        @param tax_rate Tasa impositiva snapshot cuando se crea una línea nueva.

        @exception AlreadyConfirmedOrderError Si el pedido no se encuentra en DRAFT.
        @exception InvalidQuantityError Si quantity es menor o igual a cero (RN-01).
        """
        if self.status != OrderStatus.DRAFT:
            raise AlreadyConfirmedOrderError("Cannot add items to a non-DRAFT order")
        if quantity <= 0:
            raise InvalidQuantityError("Quantity must be greater than zero")

        # --------------------------------------------------------
        # Búsqueda de línea existente para preservar snapshot inicial
        # --------------------------------------------------------
        existing_item = next((item for item in self.items if item.product_id == product_id), None)
        if existing_item:
            existing_item.quantity += quantity
        else:
            from uuid import uuid4

            new_item = OrderItem(
                id=uuid4(),
                product_id=product_id,
                unit_price=unit_price,
                tax_rate=tax_rate,
                quantity=quantity,
            )
            self.items.append(new_item)

        self.updated_at = datetime.now()
