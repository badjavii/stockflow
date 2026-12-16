"""Mapper entre entidades de dominio y modelos SQLAlchemy."""
from decimal import Decimal
from datetime import datetime
from uuid import UUID

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.adapters.outbound.persistence.models import OrderModel, OrderItemModel


class OrderMapper:
    """Mapper estático para convertir entre dominio y persistencia."""

    @staticmethod
    def to_model(domain_order: Order) -> OrderModel:
        """Convierte entidad de dominio a modelo SQLAlchemy."""
        model = OrderModel(
            id=domain_order.id,
            customer_id=domain_order.customer_id,
            status=domain_order.status.value,
            created_at=domain_order.created_at,
            updated_at=domain_order.updated_at,
        )

        # Mapear items
        for item in domain_order.items:
            item_model = OrderItemModel(
                id=item.id,
                order_id=domain_order.id,
                product_id=item.product_id,
                unit_price=item.unit_price,
                tax_rate=item.tax_rate,
                quantity=item.quantity,
            )
            model.items.append(item_model)

        return model

    @staticmethod
    def to_domain(model: OrderModel) -> Order:
        """Convierte modelo SQLAlchemy a entidad de dominio."""
        items = [
            OrderItem(
                id=item.id,
                product_id=item.product_id,
                unit_price=item.unit_price,
                tax_rate=item.tax_rate,
                quantity=item.quantity,
            )
            for item in model.items
        ]

        return Order(
            id=model.id,
            customer_id=model.customer_id,
            status=OrderStatus(model.status),
            items=items,
            created_at=model.created_at,
            updated_at=model.updated_at,
        )