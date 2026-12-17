# ============================================================
"""
@file tests/unit/orders/test_persistence_repository.py
@author Marco Girotto
@brief Pruebas unitarias de SqlAlchemyOrderRepository y mapeo con OrderMapper.

@see app/orders/adapters/outbound/persistence/repository.py
@see specs/orders/spec.md
"""
# ============================================================

import pytest
from decimal import Decimal
from uuid import uuid4, UUID
from datetime import datetime, timezone
from unittest.mock import Mock, MagicMock, patch

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.application.ports.order_repository import OrderRepository
from app.orders.adapters.outbound.persistence.mapper import OrderMapper
from app.orders.adapters.outbound.persistence.repository import SqlAlchemyOrderRepository
from app.orders.adapters.outbound.persistence.models import OrderModel, OrderItemModel


# ============================================================
# Pruebas del repositorio SQLAlchemy de pedidos
# ============================================================


class TestSqlAlchemyOrderRepository:
    """
    @brief Pruebas unitarias de lectura, guardado y listado sobre sesión simulada.
    """

    def setup_method(self):
        """Configurar mocks para cada test."""
        self.mock_session = Mock()
        self.repo = SqlAlchemyOrderRepository(session=self.mock_session)

    def test_repository_implements_order_repository_port(self) -> None:
        """SqlAlchemyOrderRepository debe implementar la interfaz OrderRepository."""
        assert isinstance(self.repo, OrderRepository)

    def test_get_by_id_returns_none_when_not_found(self) -> None:
        """get_by_id debe retornar None si no existe."""
        order_id = uuid4()
        self.mock_session.get.return_value = None

        result = self.repo.get_by_id(order_id)

        assert result is None
        self.mock_session.get.assert_called_once_with(OrderModel, order_id)

    def test_get_by_id_returns_domain_order_when_found(self) -> None:
        """get_by_id debe retornar Order de dominio si existe."""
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
                    unit_price=Decimal("10.00"),
                    tax_rate=Decimal("0.16"),
                    quantity=2,
                )
            ],
        )
        self.mock_session.get.return_value = model

        result = self.repo.get_by_id(order_id)

        assert result is not None
        assert isinstance(result, Order)
        assert result.id == order_id
        assert result.customer_id == customer_id
        assert result.status == OrderStatus.CONFIRMED
        assert result.created_at == now
        assert result.updated_at == now
        assert len(result.items) == 1
        assert result.items[0].product_id == product_id

    def test_save_persists_new_order(self) -> None:
        """save debe persistir un nuevo pedido usando merge."""
        domain_order = Order(
            id=uuid4(),
            customer_id=uuid4(),
            status=OrderStatus.DRAFT,
            items=[
                OrderItem(
                    id=uuid4(),
                    product_id=uuid4(),
                    unit_price=Decimal("15.00"),
                    tax_rate=Decimal("0.00"),
                    quantity=1,
                )
            ],
        )

        self.repo.save(domain_order)

        # Verificar que se llamó merge con un OrderModel (merge maneja insert y update)
        self.mock_session.merge.assert_called_once()
        merged_model = self.mock_session.merge.call_args[0][0]
        assert isinstance(merged_model, OrderModel)
        assert merged_model.id == domain_order.id
        assert merged_model.customer_id == domain_order.customer_id
        assert merged_model.status == "DRAFT"
        assert len(merged_model.items) == 1

    def test_save_updates_existing_order(self) -> None:
        """save debe actualizar un pedido existente (merge)."""
        existing_id = uuid4()
        domain_order = Order(
            id=existing_id,
            customer_id=uuid4(),
            status=OrderStatus.CONFIRMED,
            items=[],
        )

        self.repo.save(domain_order)

        # Debe usar merge para actualizar
        self.mock_session.merge.assert_called_once()
        merged_model = self.mock_session.merge.call_args[0][0]
        assert isinstance(merged_model, OrderModel)
        assert merged_model.id == existing_id
        assert merged_model.status == "CONFIRMED"

    def test_save_uses_mapper_correctly(self) -> None:
        """save debe usar OrderMapper para convertir dominio a modelo."""
        domain_order = Order(
            id=uuid4(),
            customer_id=uuid4(),
            status=OrderStatus.DRAFT,
            items=[],
        )

        with patch.object(OrderMapper, 'to_model') as mock_to_model:
            mock_model = Mock(spec=OrderModel)
            mock_to_model.return_value = mock_model

            self.repo.save(domain_order)

            mock_to_model.assert_called_once_with(domain_order)
            self.mock_session.merge.assert_called_once_with(mock_model)

    def test_repository_does_not_validate_business_rules(self) -> None:
        """El repositorio NO debe validar reglas de negocio."""
        # Guardar orden con items inválidos no debe fallar en el repo
        domain_order = Order(
            id=uuid4(),
            customer_id=uuid4(),
            status=OrderStatus.DRAFT,
            items=[
                OrderItem(
                    id=uuid4(),
                    product_id=uuid4(),  # Producto inexistente
                    unit_price=Decimal("10.00"),
                    tax_rate=Decimal("0.16"),
                    quantity=999,  # Stock insuficiente
                )
            ],
        )

        # No debe lanzar excepción
        self.repo.save(domain_order)
        self.mock_session.merge.assert_called_once()

    def test_repository_does_not_calculate_totals(self) -> None:
        """El repositorio NO debe calcular totales."""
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

        self.repo.save(domain_order)

        # Verificar que no se accede a métodos de cálculo
        added_model = self.mock_session.merge.call_args[0][0]
        assert not hasattr(added_model, 'calculate_total')
        assert not hasattr(added_model, 'calculate_subtotal')


# ============================================================
# Pruebas de integración repositorio-mapeador en memoria
# ============================================================


class TestRepositoryIntegrationWithMapper:
    """
    @brief Pruebas de ida y vuelta de agregados mediante OrderMapper.
    """

    def test_round_trip_domain_model_domain(self) -> None:
        """Dominio → Modelo → Dominio debe preservar todos los datos."""
        original = Order(
            id=uuid4(),
            customer_id=uuid4(),
            status=OrderStatus.CONFIRMED,
            items=[
                OrderItem(
                    id=uuid4(),
                    product_id=uuid4(),
                    unit_price=Decimal("25.50"),
                    tax_rate=Decimal("0.16"),
                    quantity=3,
                ),
                OrderItem(
                    id=uuid4(),
                    product_id=uuid4(),
                    unit_price=Decimal("10.00"),
                    tax_rate=Decimal("0.00"),
                    quantity=1,
                ),
            ],
        )

        # Dominio → Modelo
        model = OrderMapper.to_model(original)
        # Modelo → Dominio
        result = OrderMapper.to_domain(model)

        assert result.id == original.id
        assert result.customer_id == original.customer_id
        assert result.status == original.status
        assert result.created_at == original.created_at
        assert result.updated_at == original.updated_at
        assert len(result.items) == len(original.items)

        for orig_item, res_item in zip(original.items, result.items):
            assert res_item.id == orig_item.id
            assert res_item.product_id == orig_item.product_id
            assert res_item.unit_price == orig_item.unit_price
            assert res_item.tax_rate == orig_item.tax_rate
            assert res_item.quantity == orig_item.quantity