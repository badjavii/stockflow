# ============================================================
"""
@file app/inventory/adapters/outbound/persistence/stock.py
@author Gustavo Morales
@brief Consulta de saldos en PostgreSQL.
@details Lee una columna sin reservar ni bloquear la fila para escritura.
@see specs/inventory/RF-05/task.md
"""
# ============================================================

from decimal import Decimal
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.inventory.domain.exceptions import InsufficientStockError

from .models import ProductModel


class SqlAlchemyStockReader:
    """
    @brief Implementa el puerto de lectura de saldo.
    @details Evita escrituras automáticas de la sesión durante la consulta.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_stock(self, product_id: UUID) -> int | None:
        """
        @brief Consulta un producto por su clave primaria.
        @param product_id Identificador del producto.
        @return Saldo persistido o None cuando falta el producto.
        """
        with self.session.no_autoflush:
            return self.session.scalar(
                select(ProductModel.stock).where(ProductModel.id == product_id)
            )

    def get_price(self, product_id: UUID) -> Decimal | None:
        """
        @brief Consulta el precio unitario persistido de un producto.
        @param product_id Identificador del producto.
        @return Precio unitario decimal o None cuando falta el producto.
        """
        with self.session.no_autoflush:
            return self.session.scalar(
                select(ProductModel.price).where(ProductModel.id == product_id)
            )


# ============================================================
class SqlAlchemyStockWriter:
    """
    @brief Protege y descuenta saldos en la sesión de la operación.
    @details La transacción externa conserva los bloqueos hasta su cierre.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def lock_balances(self, product_ids: list[UUID]) -> dict[UUID, int]:
        """
        @brief Bloquea productos por UUID ascendente.
        @param product_ids Identificadores solicitados en cualquier orden.
        @return Saldos vigentes de las filas existentes.
        """
        statement = (
            select(ProductModel.id, ProductModel.stock)
            .where(ProductModel.id.in_(product_ids))
            .order_by(ProductModel.id)
            .with_for_update()
        )
        return dict(self.session.execute(statement).all())

    def deduct(self, demand: dict[UUID, int]) -> None:
        """
        @brief Aplica el lote validado sin confirmar la transacción.
        @details El llamador mantiene el bloqueo y revierte cualquier fallo.
        @param demand Unidades positivas consolidadas por producto.
        @exception InsufficientStockError La actualización perdió su condición.
        """
        for product_id, quantity in sorted(demand.items()):
            statement = (
                update(ProductModel)
                .where(ProductModel.id == product_id, ProductModel.stock >= quantity)
                .values(stock=ProductModel.stock - quantity)
                .returning(ProductModel.id)
            )
            if self.session.scalar(statement) is None:
                raise InsufficientStockError(product_id)
