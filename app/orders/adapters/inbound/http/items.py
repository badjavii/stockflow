# ============================================================
"""
@file app/orders/adapters/inbound/http/items.py
@author Gustavo Morales
@brief Composición de la incorporación autenticada de ítems.
@details El bloqueo del pedido y la consulta de disponibilidad comparten sesión.
@see specs/inventory/RF-05/task.md
"""
# ============================================================

from collections.abc import Iterator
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
from app.orders.application.use_cases import AddItemToOrderUseCase


def customer_id(actor: VerifiedActor = Depends(catalog.current_actor)) -> UUID:
    """
    @brief Restringe la incorporación al perfil cliente.
    @param actor Identidad verificada.
    @return UUID para comprobar la propiedad en Orders.
    @exception HTTPException Perfil sin permiso de escritura.
    """
    if actor.role != "CUSTOMER":
        raise HTTPException(403, "Customer role required")
    return actor.user_id


def item_use_case() -> Iterator[AddItemToOrderUseCase]:
    """
    @brief Crea dependencias aisladas por solicitud.
    @details La salida normal confirma los cambios y una excepción los revierte.
    @return Caso de uso con adaptadores de la misma sesión.
    """
    with Session(catalog.get_engine()) as session, session.begin():
        with StockOperation(SqlAlchemyStockWriter(session)) as operation:
            adapter = InventoryAdapter(
                AvailabilityService(SqlAlchemyStockReader(session)), operation
            )
            yield AddItemToOrderUseCase(LockedOrderRepository(session), adapter)
