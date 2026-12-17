# ============================================================
"""
@file app/orders/adapters/outbound/persistence/repository.py
@author Marco Girotto, Gustavo Morales
@brief Repositorios SQLAlchemy que implementan OrderRepository.

@details SqlAlchemyOrderRepository provee lectura y persistencia sin commits
         independientes (la transacción pertenece al llamador) y
         LockedOrderRepository añade bloqueo pesimista de fila para escrituras.

@see app/orders/application/ports/order_repository.py
@see specs/orders/spec.md
@see specs/inventory/RF-05/task.md
"""
# ============================================================

from typing import List, Optional
from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from app.orders.adapters.outbound.persistence.mapper import OrderMapper
from app.orders.adapters.outbound.persistence.models import OrderModel
from app.orders.application.ports.order_repository import OrderRepository
from app.orders.domain.entities import Order


# ============================================================
# Repositorio base SQLAlchemy de pedidos
# ============================================================


class SqlAlchemyOrderRepository(OrderRepository):
    """
    @brief Implementación SQLAlchemy del puerto OrderRepository.
    """

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, order_id: UUID) -> Optional[Order]:
        """
        @brief Recupera un pedido por UUID sin bloqueo de fila.

        @param order_id Identificador UUID del pedido.
        @return Entidad Order reconstruida o None si no existe.
        """
        model = self.session.get(OrderModel, order_id)
        if model is None:
            return None
        return OrderMapper.to_domain(model)

    def save(self, order: Order) -> None:
        """
        @brief Inserta o actualiza el pedido y sus ítems mediante merge y flush sin commit.

        @param order Entidad Order de dominio a sincronizar con la sesión activa.
        """
        model = OrderMapper.to_model(order)
        self.session.merge(model)
        self.session.flush()

    def list_by_customer(self, customer_id: UUID) -> List[Order]:
        """
        @brief Consulta todos los pedidos asociados al cliente indicado.

        @param customer_id Identificador UUID del cliente propietario.
        @return Lista de entidades Order pertenecientes al cliente.
        """
        models = (
            self.session.query(OrderModel)
            .options(joinedload(OrderModel.items))
            .filter(OrderModel.customer_id == customer_id)
            .order_by(OrderModel.created_at.desc(), OrderModel.id.asc())
            .all()
        )
        return [OrderMapper.to_domain(model) for model in models]

    def list_all(self) -> List[Order]:
        """
        @brief Consulta todos los pedidos del sistema para acceso administrativo (RF-09).

        @return Lista de entidades Order ordenadas por fecha de creación descendente.
        """
        models = (
            self.session.query(OrderModel)
            .options(joinedload(OrderModel.items))
            .order_by(OrderModel.created_at.desc(), OrderModel.id.asc())
            .all()
        )
        return [OrderMapper.to_domain(model) for model in models]


# ============================================================
class LockedOrderRepository(SqlAlchemyOrderRepository):
    """
    @brief Repositorio de pedidos para operaciones de escritura.
    @details Protege el pedido antes de recuperar sus ítems en la misma sesión.
    """

    def get_by_id(self, order_id: UUID) -> Optional[Order]:
        """
        @brief Obtiene la versión vigente bajo bloqueo de fila.
        @param order_id Pedido que se va a modificar.
        @return Pedido con ítems actualizados o None si no existe.
        """
        model = self.session.get(
            OrderModel, order_id, with_for_update=True, populate_existing=True
        )
        return OrderMapper.to_domain(model) if model is not None else None
