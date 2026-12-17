# ============================================================
"""
@file app/orders/adapters/inbound/http/items.py
@author Gustavo Morales, Javier Otero
@brief Composición de dependencias reales e infraestructura compartida para Orders.
@details Conecta todas las operaciones de Orders con la identidad real de
         Identity, sesiones de lectura aisladas para consultas y sesiones
         transaccionales mediante session_scope para creación, adición de ítems
         y confirmación atómica con Inventory.
@see specs/inventory/RF-05/task.md
@see specs/integration/spec.md
@see specs/integration/plan.md
"""
# ============================================================

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import Depends
from sqlalchemy.orm import Session, sessionmaker

from app.identity.adapters.inbound.dependencies import (
    get_db_session,
    get_session_factory,
    require_customer,
)
from app.identity.domain.models import AuthenticatedUser
from app.infrastructure.database import session_scope
from app.inventory.adapters.outbound.persistence.stock import (
    SqlAlchemyStockReader,
    SqlAlchemyStockWriter,
)
from app.inventory.application.availability import AvailabilityService
from app.inventory.application.stock import StockOperation
from app.orders.adapters.outbound.inventory.adapter import InventoryAdapter
from app.orders.adapters.outbound.persistence.repository import (
    LockedOrderRepository,
    SqlAlchemyOrderRepository,
)
from app.orders.application.use_cases import (
    AddItemToOrderUseCase,
    ConfirmOrderUseCase,
    CreateOrderUseCase,
    GetOrderUseCase,
    ListOrdersUseCase,
)


def customer_id(
    current_user: Annotated[AuthenticatedUser, Depends(require_customer)],
) -> UUID:
    """
    @brief Restringe las operaciones mutadoras al perfil CUSTOMER verificado por Identity.
    @param current_user Identidad autenticada y vigente entregada por require_customer.
    @return UUID del cliente para asignar o comprobar la propiedad en Orders.
    """
    return current_user.user_id


@contextmanager
def _order_transaction(
    session_factory: sessionmaker[Session],
) -> Iterator[tuple[LockedOrderRepository, InventoryAdapter]]:
    """
    @brief Crea dependencias aisladas por solicitud dentro de la misma transacción.
    @details La salida normal confirma los cambios vía session_scope y una
             excepción revierte completamente la transacción.
    @param session_factory Factoría compartida de sesiones SQLAlchemy.
    @return Adaptadores de Orders e Inventory sobre la misma Session.
    """
    with session_scope(session_factory) as session:
        with StockOperation(SqlAlchemyStockWriter(session)) as operation:
            adapter = InventoryAdapter(
                AvailabilityService(SqlAlchemyStockReader(session)),
                operation,
            )
            yield LockedOrderRepository(session), adapter


# ============================================================
# Factorías de casos de uso por operación HTTP
# ============================================================


def create_order_use_case(
    session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> Iterator[CreateOrderUseCase]:
    """
    @brief Provee CreateOrderUseCase dentro de una transacción confirmada por solicitud.
    @param session_factory Factoría compartida de sesiones SQLAlchemy.
    @return Caso de uso conectado a SqlAlchemyOrderRepository.
    """
    with session_scope(session_factory) as session:
        yield CreateOrderUseCase(order_repo=SqlAlchemyOrderRepository(session))


def get_order_use_case(
    session: Annotated[Session, Depends(get_db_session)],
) -> GetOrderUseCase:
    """
    @brief Provee GetOrderUseCase en una sesión de solo lectura aislada.
    @param session Sesión SQLAlchemy por solicitud entregada por get_db_session.
    @return Caso de uso de consulta individual.
    """
    return GetOrderUseCase(order_repo=SqlAlchemyOrderRepository(session))


def list_orders_use_case(
    session: Annotated[Session, Depends(get_db_session)],
) -> ListOrdersUseCase:
    """
    @brief Provee ListOrdersUseCase en una sesión de solo lectura aislada.
    @param session Sesión SQLAlchemy por solicitud entregada por get_db_session.
    @return Caso de uso de listado de pedidos por perfil.
    """
    return ListOrdersUseCase(order_repo=SqlAlchemyOrderRepository(session))


def item_use_case(
    session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> Iterator[AddItemToOrderUseCase]:
    """@brief Incorpora ítems bajo el mismo bloqueo utilizado para confirmar."""
    with _order_transaction(session_factory) as (orders, inventory):
        yield AddItemToOrderUseCase(orders, inventory)


def confirmation_use_case(
    session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)],
) -> Iterator[ConfirmOrderUseCase]:
    """
    @brief Proporciona la confirmación transaccional del pedido.
    @details El cierre de la dependencia confirma antes de enviar la respuesta HTTP.
    @param session_factory Factoría compartida de sesiones SQLAlchemy.
    @return Caso de uso con descuento y guardado en una sola transacción.
    """
    with _order_transaction(session_factory) as (orders, inventory):
        yield ConfirmOrderUseCase(orders, inventory)
