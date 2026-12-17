# ============================================================
"""
@file app/orders/adapters/outbound/persistence/mapper.py
@author Marco Girotto
@brief Mapeador bidireccional entre entidades Order/OrderItem y modelos ORM.

@details Traduce agregados de dominio hacia OrderModel/OrderItemModel y
         reconstruye entidades de dominio desde filas SQLAlchemy sin
         ejecutar cálculos de totales ni reglas de stock.

@see app/orders/domain/entities.py
@see app/orders/adapters/outbound/persistence/models.py
"""
# ============================================================

from app.orders.adapters.outbound.persistence.models import OrderItemModel, OrderModel
from app.orders.domain.entities import Order, OrderItem, OrderStatus


class OrderMapper:
    """
    @brief Conversor estático entre dominio Orders y persistencia SQLAlchemy.
    """

    @staticmethod
    def to_model(domain_order: Order) -> OrderModel:
        """
        @brief Convierte una entidad Order y sus ítems al árbol ORM de SQLAlchemy.

        @param domain_order Entidad Order de dominio.
        @return Instancia OrderModel con sus OrderItemModel asociados sin adjuntar a sesión.
        """
        model = OrderModel(
            id=domain_order.id,
            customer_id=domain_order.customer_id,
            status=domain_order.status.value,
            created_at=domain_order.created_at,
            updated_at=domain_order.updated_at,
        )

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
        """
        @brief Reconstruye una entidad Order de dominio a partir de un OrderModel.

        @param model Instancia OrderModel recuperada de SQLAlchemy.
        @return Entidad Order con sus líneas mapeadas y estado OrderStatus.
        """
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
