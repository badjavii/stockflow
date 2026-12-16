from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime
from enum import Enum
from typing import List
from uuid import UUID


from app.orders.domain.exceptions import EmptyOrderError, AlreadyConfirmedOrderError, InvalidQuantityError


class OrderStatus(str, Enum):
    DRAFT = "DRAFT"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


@dataclass
class OrderItem:
    id: UUID
    product_id: UUID
    unit_price: Decimal
    tax_rate: Decimal
    quantity: int

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            from app.orders.domain.exceptions import InvalidQuantityError
            raise InvalidQuantityError("Quantity must be greater than zero")
        # Normalizar a 2 decimales
        self.unit_price = self.unit_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        self.tax_rate = self.tax_rate.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    def calculate_subtotal(self) -> Decimal:
        return (self.unit_price * self.quantity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def calculate_tax(self) -> Decimal:
        return (self.calculate_subtotal() * self.tax_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def calculate_total(self) -> Decimal:
        return (self.calculate_subtotal() + self.calculate_tax()).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass
class Order:
    id: UUID
    customer_id: UUID
    status: OrderStatus
    items: List[OrderItem]
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def calculate_subtotal(self) -> Decimal:
        return sum((item.calculate_subtotal() for item in self.items), Decimal("0.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def calculate_tax(self) -> Decimal:
        return sum((item.calculate_tax() for item in self.items), Decimal("0.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def calculate_total(self) -> Decimal:
        return sum((item.calculate_total() for item in self.items), Decimal("0.00")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def confirm(self) -> None:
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
        if self.status != OrderStatus.DRAFT:
            raise AlreadyConfirmedOrderError("Cannot add items to a non-DRAFT order")
        if quantity <= 0:
            raise InvalidQuantityError("Quantity must be greater than zero")

        # Check if item already exists for this product
        existing_item = next((item for item in self.items if item.product_id == product_id), None)
        if existing_item:
            # Increment quantity, keep original snapshot prices
            existing_item.quantity += quantity
        else:
            # Create new item with snapshot of price and tax_rate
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