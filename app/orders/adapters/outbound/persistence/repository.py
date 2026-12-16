"""Repositorio SQLAlchemy implementando el puerto OrderRepository."""
from typing import List, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.orders.application.ports.order_repository import OrderRepository
from app.orders.domain.entities import Order
from app.orders.adapters.outbound.persistence.models import OrderModel
from app.orders.adapters.outbound.persistence.mapper import OrderMapper


class SqlAlchemyOrderRepository(OrderRepository):
    """Implementación de OrderRepository usando SQLAlchemy."""

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, order_id: UUID) -> Optional[Order]:
        model = self.session.get(OrderModel, order_id)
        if model is None:
            return None
        return OrderMapper.to_domain(model)

    def save(self, order: Order) -> None:
        model = OrderMapper.to_model(order)
        # Usar merge para manejar tanto insert como update
        self.session.merge(model)
        self.session.flush()

    def list_by_customer(self, customer_id: UUID) -> List[Order]:
        models = (
            self.session.query(OrderModel)
            .filter(OrderModel.customer_id == customer_id)
            .all()
        )
        return [OrderMapper.to_domain(model) for model in models]