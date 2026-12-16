# ============================================================
"""
@file app/inventory/domain/stock.py
@author Gustavo Morales
@brief Reglas de disponibilidad de inventario.
@details Evalúa el saldo sin reservar ni descontar unidades.
@see specs/inventory/RF-05/spec.md
"""
# ============================================================


from collections.abc import Iterable, Mapping
from uuid import UUID

from app.inventory.domain.exceptions import (
    InsufficientStockError, InvalidQuantityError, ProductNotFoundError,
)


def has_available_stock(stock: int, quantity: int) -> bool:
    """
    @brief Determina si el saldo cubre el incremento solicitado.
    @details La cantidad debe representar unidades enteras positivas.
    @param stock Existencias del producto.
    @param quantity Incremento solicitado.
    @return Verdadero si el saldo cubre la cantidad válida.
    """
    return type(quantity) is int and 0 < quantity <= stock


# ============================================================
def consolidate_demand(items: Iterable[tuple[UUID, int]]) -> dict[UUID, int]:
    """
    @brief Acumula cantidades por producto.
    @details Evalúa cada línea antes de sumarla.
    @param items Pares de producto y cantidad.
    @return Demanda total por identificador.
    @exception InvalidQuantityError Cantidad distinta de un entero positivo.
    """
    demand: dict[UUID, int] = {}
    for product_id, quantity in items:
        if type(quantity) is not int or quantity <= 0:
            raise InvalidQuantityError(product_id)
        demand[product_id] = demand.get(product_id, 0) + quantity
    return demand


def validate_demand(demand: Mapping[UUID, int], balances: Mapping[UUID, int]) -> None:
    """
    @brief Verifica todos los saldos antes del descuento.
    @details No modifica la demanda ni las existencias.
    @param demand Cantidades consolidadas.
    @param balances Saldos por identificador.
    @exception ProductNotFoundError Producto ausente.
    @exception InsufficientStockError Saldo inferior a la demanda.
    """
    for product_id, quantity in demand.items():
        if product_id not in balances:
            raise ProductNotFoundError(product_id)
        if not has_available_stock(balances[product_id], quantity):
            raise InsufficientStockError(product_id)
