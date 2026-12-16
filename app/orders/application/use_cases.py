from dataclasses import dataclass
from decimal import Decimal
from typing import List
from uuid import UUID

from app.orders.application.ports.order_repository import OrderRepository
from app.orders.application.ports.inventory_port import InventoryPort
from app.orders.domain.entities import Order, OrderStatus
from app.orders.domain.exceptions import (
    OrderNotFoundError,
    UnauthorizedOrderAccessError,
    EmptyOrderError,
    AlreadyConfirmedOrderError,
    InvalidQuantityError,
    InsufficientStockError,
)


@dataclass
class ConfirmOrderInput:
    order_id: UUID
    user_id: UUID


@dataclass
class ConfirmOrderOutput:
    order: Order


class ConfirmOrderUseCase:
    def __init__(self, order_repo: OrderRepository, inventory_port: InventoryPort):
        self.order_repo = order_repo
        self.inventory_port = inventory_port

    def execute(self, order_id: UUID, user_id: UUID) -> ConfirmOrderOutput:
        order = self.order_repo.get_by_id(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found")

        if order.customer_id != user_id:
            raise UnauthorizedOrderAccessError("User is not the owner of this order")

        # Validate order can be confirmed (without mutating state)
        if not order.items:
            raise EmptyOrderError("Cannot confirm an empty order")
        if order.status != OrderStatus.DRAFT:
            raise AlreadyConfirmedOrderError("Order can only be confirmed from DRAFT status")

        # Try to deduct stock first - if this fails, order remains unchanged
        items = [(item.product_id, item.quantity) for item in order.items]
        self.inventory_port.deduct_stock(items)

        # Only confirm and save if stock deduction succeeded
        order.confirm()
        self.order_repo.save(order)

        return ConfirmOrderOutput(order=order)


@dataclass
class CreateOrderOutput:
    order: Order


class CreateOrderUseCase:
    def __init__(self, order_repo: OrderRepository):
        self.order_repo = order_repo

    def execute(self, customer_id: UUID) -> CreateOrderOutput:
        from datetime import datetime
        from uuid import uuid4
        
        order = Order(
            id=uuid4(),
            customer_id=customer_id,
            status=OrderStatus.DRAFT,
            items=[],
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        
        self.order_repo.save(order)
        return CreateOrderOutput(order=order)


@dataclass
class AddItemToOrderInput:
    order_id: UUID
    product_id: UUID
    quantity: int
    unit_price: Decimal
    tax_rate: Decimal


@dataclass
class AddItemToOrderOutput:
    order: Order


class AddItemToOrderUseCase:
    def __init__(self, order_repo: OrderRepository, inventory_port: InventoryPort):
        self.order_repo = order_repo
        self.inventory_port = inventory_port

    def execute(
        self,
        order_id: UUID,
        product_id: UUID,
        quantity: int,
        unit_price: Decimal,
        tax_rate: Decimal,
        user_id: UUID,
    ) -> AddItemToOrderOutput:
        order = self.order_repo.get_by_id(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found")

        # Check authorization (RN-07)
        if order.customer_id != user_id:
            raise UnauthorizedOrderAccessError("User is not the owner of this order")

        # Validate quantity
        if quantity <= 0:
            raise InvalidQuantityError("Quantity must be greater than zero")

        # Cannot add items to non-DRAFT orders
        if order.status != OrderStatus.DRAFT:
            raise AlreadyConfirmedOrderError("Cannot add items to a non-DRAFT order")

        # Check availability in inventory
        if not self.inventory_port.check_availability(product_id, quantity):
            raise InsufficientStockError(f"Insufficient stock for product {product_id}")

        # Add item to order (domain handles snapshot logic)
        order.add_item(
            product_id=product_id,
            quantity=quantity,
            unit_price=unit_price,
            tax_rate=tax_rate,
        )

        self.order_repo.save(order)
        return AddItemToOrderOutput(order=order)


@dataclass
class GetOrderOutput:
    order: Order


class GetOrderUseCase:
    def __init__(self, order_repo: OrderRepository):
        self.order_repo = order_repo

    def execute(self, order_id: UUID, user_id: UUID) -> GetOrderOutput:
        order = self.order_repo.get_by_id(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found")

        if order.customer_id != user_id:
            raise UnauthorizedOrderAccessError("User is not the owner of this order")

        return GetOrderOutput(order=order)


@dataclass
class ListOrdersOutput:
    orders: List[Order]


class ListOrdersUseCase:
    def __init__(self, order_repo: OrderRepository):
        self.order_repo = order_repo

    def execute(self, user_id: UUID) -> ListOrdersOutput:
        orders = self.order_repo.list_by_customer(user_id)
        return ListOrdersOutput(orders=orders)