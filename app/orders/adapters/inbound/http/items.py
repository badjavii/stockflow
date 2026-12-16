# ============================================================
"""
@file app/orders/adapters/inbound/http/items.py
@author Gustavo Morales
@brief Composición de la escritura autenticada de pedidos.
@details El bloqueo del pedido y la consulta de disponibilidad comparten sesión.
@see specs/inventory/RF-05/task.md
"""
# ============================================================

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.inventory.adapters.inbound.http import router as catalog
from app.inventory.adapters.outbound.persistence.stock import (
    SqlAlchemyStockReader, SqlAlchemyStockWriter,
)
from app.inventory.application.availability import AvailabilityService
from app.inventory.application.stock import StockOperation
from app.inventory.application.use_cases import VerifiedActor
from app.orders.adapters.outbound.inventory.adapter import InventoryAdapter
from app.orders.adapters.outbound.persistence.repository import LockedOrderRepository
from app.orders.application.use_cases import AddItemToOrderUseCase, ConfirmOrderUseCase


def customer_id(actor: VerifiedActor = Depends(catalog.current_actor)) -> UUID:
    """
    @brief Restringe la escritura al perfil cliente.
    @param actor Identidad verificada.
    @return UUID para comprobar la propiedad en Orders.
    @exception HTTPException Perfil sin permiso de escritura.
    """
    if actor.role != "CUSTOMER":
        raise HTTPException(403, "Customer role required")
    return actor.user_id


@contextmanager
def _order_transaction() -> Iterator[tuple[LockedOrderRepository, InventoryAdapter]]:
    """
    @brief Crea dependencias aisladas por solicitud.
    @details La salida normal confirma los cambios y una excepción los revierte.
    @return Adaptadores de la misma sesión.
    """
    with Session(catalog.get_engine()) as session, session.begin():
        with StockOperation(SqlAlchemyStockWriter(session)) as operation:
            adapter = InventoryAdapter(
                AvailabilityService(SqlAlchemyStockReader(session)), operation
            )
            yield LockedOrderRepository(session), adapter


# ============================================================
def item_use_case() -> Iterator[AddItemToOrderUseCase]:
    """@brief Incorpora ítems bajo el mismo bloqueo utilizado para confirmar."""
    with _order_transaction() as (orders, inventory):
        yield AddItemToOrderUseCase(orders, inventory)


def confirmation_use_case() -> Iterator[ConfirmOrderUseCase]:
    """
    @brief Proporciona la confirmación transaccional del pedido.
    @details El cierre de la dependencia precede al envío de la respuesta HTTP.
    @return Caso de uso con descuento y guardado en una sola transacción.
    """
    with _order_transaction() as (orders, inventory):
        yield ConfirmOrderUseCase(orders, inventory)
