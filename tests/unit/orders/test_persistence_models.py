# ============================================================
"""
@file tests/unit/orders/test_persistence_models.py
@author Marco Girotto
@brief Pruebas unitarias de OrderModel, OrderItemModel y OrderMapper.

@see app/orders/adapters/outbound/persistence/models.py
@see app/orders/adapters/outbound/persistence/mapper.py
"""
# ============================================================

import pytest
from decimal import Decimal
from uuid import uuid4, UUID
from datetime import datetime, timedelta, timezone

from app.orders.adapters.outbound.persistence.models import OrderModel, OrderItemModel
from app.orders.domain.entities import Order, OrderItem, OrderStatus


# ============================================================
# Pruebas de definición ORM y relaciones
# ============================================================


class TestOrderModel:
    """
    @brief Pruebas de columnas y tipos del modelo ORM OrderModel.
    """
    def test_order_model_has_uuid_pk(self) -> None:
        """OrderModel debe tener UUID como primary key."""
        order_id = uuid4()
        model = OrderModel(
            id=order_id,
            customer_id=uuid4(),
            status="DRAFT",
        )
        assert model.id == order_id
        assert isinstance(model.id, UUID)

    def test_order_model_has_customer_id_fk(self) -> None:
        """OrderModel debe tener customer_id como UUID (FK hacia users)."""
        customer_id = uuid4()
        model = OrderModel(
            id=uuid4(),
            customer_id=customer_id,
            status="DRAFT",
        )
        assert model.customer_id == customer_id
        assert isinstance(model.customer_id, UUID)

    def test_order_model_status_field(self) -> None:
        """OrderModel debe tener campo status."""
        model = OrderModel(
            id=uuid4(),
            customer_id=uuid4(),
            status="CONFIRMED",
        )
        assert model.status == "CONFIRMED"

    def test_order_model_timestamps(self) -> None:
        """OrderModel debe tener created_at y updated_at."""
        now = datetime.now(timezone.utc)
        model = OrderModel(
            id=uuid4(),
            customer_id=uuid4(),
            status="DRAFT",
            created_at=now,
            updated_at=now,
        )
        assert model.created_at == now
        assert model.updated_at == now
        assert model.created_at.utcoffset() == timedelta(0)


class TestOrderItemModel:
    """
    @brief Pruebas de columnas y tipos del modelo ORM OrderItemModel.
    """
    def test_order_item_model_has_uuid_pk(self) -> None:
        """OrderItemModel debe tener UUID como primary key."""
        item_id = uuid4()
        model = OrderItemModel(
            id=item_id,
            order_id=uuid4(),
            product_id=uuid4(),
            unit_price=Decimal("10.00"),
            tax_rate=Decimal("0.16"),
            quantity=2,
        )
        assert model.id == item_id
        assert isinstance(model.id, UUID)

    def test_order_item_model_has_order_fk(self) -> None:
        """OrderItemModel debe tener order_id como FK hacia orders."""
        order_id = uuid4()
        model = OrderItemModel(
            id=uuid4(),
            order_id=order_id,
            product_id=uuid4(),
            unit_price=Decimal("10.00"),
            tax_rate=Decimal("0.16"),
            quantity=1,
        )
        assert model.order_id == order_id
        assert isinstance(model.order_id, UUID)

    def test_order_item_model_has_product_id(self) -> None:
        """OrderItemModel debe tener product_id como UUID."""
        product_id = uuid4()
        model = OrderItemModel(
            id=uuid4(),
            order_id=uuid4(),
            product_id=product_id,
            unit_price=Decimal("10.00"),
            tax_rate=Decimal("0.16"),
            quantity=1,
        )
        assert model.product_id == product_id
        assert isinstance(model.product_id, UUID)

    def test_order_item_model_price_tax_quantity(self) -> None:
        """OrderItemModel debe guardar unit_price, tax_rate y quantity."""
        model = OrderItemModel(
            id=uuid4(),
            order_id=uuid4(),
            product_id=uuid4(),
            unit_price=Decimal("25.50"),
            tax_rate=Decimal("0.16"),
            quantity=3,
        )
        assert model.unit_price == Decimal("25.50")
        assert model.tax_rate == Decimal("0.16")
        assert model.quantity == 3


class TestModelsRelationship:
    """
    @brief Pruebas de relación ORM entre OrderModel y OrderItemModel.
    """
    def test_order_model_has_items_relationship(self) -> None:
        """OrderModel debe tener relación con OrderItemModel."""
        order_id = uuid4()
        order_model = OrderModel(
            id=order_id,
            customer_id=uuid4(),
            status="DRAFT",
        )
        item_model = OrderItemModel(
            id=uuid4(),
            order_id=order_id,
            product_id=uuid4(),
            unit_price=Decimal("10.00"),
            tax_rate=Decimal("0.16"),
            quantity=1,
        )
        # Verificar que existe la relación (se probará con BD real en integración)
        assert hasattr(order_model, 'items')


# ============================================================
# Pruebas del mapeador OrderMapper
# ============================================================


class TestDomainToModelMapper:
    """
    @brief Pruebas de conversión bidireccional entre dominio y SQLAlchemy.
    """

    def test_order_to_model_preserves_id(self) -> None:
        """El mapper debe preservar el UUID del pedido."""
        from app.orders.adapters.outbound.persistence.mapper import OrderMapper

        order_id = uuid4()
        domain_order = Order(
            id=order_id,
            customer_id=uuid4(),
            status=OrderStatus.DRAFT,
            items=[],
        )

        model = OrderMapper.to_model(domain_order)
        assert model.id == order_id

    def test_order_to_model_preserves_customer_id(self) -> None:
        """El mapper debe preservar el customer_id."""
        from app.orders.adapters.outbound.persistence.mapper import OrderMapper

        customer_id = uuid4()
        domain_order = Order(
            id=uuid4(),
            customer_id=customer_id,
            status=OrderStatus.DRAFT,
            items=[],
        )

        model = OrderMapper.to_model(domain_order)
        assert model.customer_id == customer_id

    def test_order_to_model_preserves_status(self) -> None:
        """El mapper debe preservar el status."""
        from app.orders.adapters.outbound.persistence.mapper import OrderMapper

        domain_order = Order(
            id=uuid4(),
            customer_id=uuid4(),
            status=OrderStatus.CONFIRMED,
            items=[],
        )

        model = OrderMapper.to_model(domain_order)
        assert model.status == "CONFIRMED"

    def test_order_to_model_maps_items(self) -> None:
        """El mapper debe mapear los items del pedido."""
        from app.orders.adapters.outbound.persistence.mapper import OrderMapper

        product_id = uuid4()
        item = OrderItem(
            id=uuid4(),
            product_id=product_id,
            unit_price=Decimal("10.00"),
            tax_rate=Decimal("0.16"),
            quantity=2,
        )
        domain_order = Order(
            id=uuid4(),
            customer_id=uuid4(),
            status=OrderStatus.DRAFT,
            items=[item],
        )

        model = OrderMapper.to_model(domain_order)
        assert len(model.items) == 1
        assert model.items[0].product_id == product_id
        assert model.items[0].unit_price == Decimal("10.00")
        assert model.items[0].tax_rate == Decimal("0.16")
        assert model.items[0].quantity == 2

    def test_model_to_domain_preserves_all_fields(self) -> None:
        """El mapper inverso debe preservar todos los campos."""
        from app.orders.adapters.outbound.persistence.mapper import OrderMapper

        order_id = uuid4()
        customer_id = uuid4()
        product_id = uuid4()
        item_id = uuid4()
        now = datetime.now(timezone.utc)

        model = OrderModel(
            id=order_id,
            customer_id=customer_id,
            status="CONFIRMED",
            created_at=now,
            updated_at=now,
            items=[
                OrderItemModel(
                    id=item_id,
                    order_id=order_id,
                    product_id=product_id,
                    unit_price=Decimal("15.00"),
                    tax_rate=Decimal("0.00"),
                    quantity=1,
                )
            ],
        )

        domain_order = OrderMapper.to_domain(model)

        assert domain_order.id == order_id
        assert domain_order.customer_id == customer_id
        assert domain_order.status == OrderStatus.CONFIRMED
        assert domain_order.created_at == now
        assert domain_order.updated_at == now
        assert domain_order.created_at.utcoffset() == timedelta(0)
        assert domain_order.updated_at.utcoffset() == timedelta(0)
        assert len(domain_order.items) == 1
        assert domain_order.items[0].id == item_id
        assert domain_order.items[0].product_id == product_id
        assert domain_order.items[0].unit_price == Decimal("15.00")
        assert domain_order.items[0].tax_rate == Decimal("0.00")
        assert domain_order.items[0].quantity == 1

    def test_mapper_does_not_calculate_totals(self) -> None:
        """El mapper NO debe calcular totales (eso es lógica de dominio)."""
        from app.orders.adapters.outbound.persistence.mapper import OrderMapper

        domain_order = Order(
            id=uuid4(),
            customer_id=uuid4(),
            status=OrderStatus.DRAFT,
            items=[
                OrderItem(
                    id=uuid4(),
                    product_id=uuid4(),
                    unit_price=Decimal("10.00"),
                    tax_rate=Decimal("0.16"),
                    quantity=2,
                )
            ],
        )

        model = OrderMapper.to_model(domain_order)
        # El modelo no debe tener campos de total calculado
        assert not hasattr(model, 'total')
        assert not hasattr(model, 'subtotal')
        assert not hasattr(model, 'tax_amount')

    def test_mapper_does_not_validate_stock(self) -> None:
        """El mapper NO debe validar stock."""
        from app.orders.adapters.outbound.persistence.mapper import OrderMapper

        # Solo prueba que no llama a ningún servicio de inventario
        domain_order = Order(
            id=uuid4(),
            customer_id=uuid4(),
            status=OrderStatus.DRAFT,
            items=[
                OrderItem(
                    id=uuid4(),
                    product_id=uuid4(),  # Producto que no existe
                    unit_price=Decimal("10.00"),
                    tax_rate=Decimal("0.16"),
                    quantity=999,  # Cantidad imposible
                )
            ],
        )

        # No debe lanzar excepción
        model = OrderMapper.to_model(domain_order)
        assert model is not None

    def test_mapper_does_not_decide_status(self) -> None:
        """El mapper NO debe decidir estados (solo copiar)."""
        from app.orders.adapters.outbound.persistence.mapper import OrderMapper

        domain_order = Order(
            id=uuid4(),
            customer_id=uuid4(),
            status=OrderStatus.DRAFT,  # Estado explícito
            items=[],
        )

        model = OrderMapper.to_model(domain_order)
        assert model.status == "DRAFT"  # Copia tal cual, no infiere