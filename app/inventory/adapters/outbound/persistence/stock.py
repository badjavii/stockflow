# ============================================================
"""
@file app/inventory/adapters/outbound/persistence/stock.py
@author Gustavo Morales
@brief Consulta de saldos en PostgreSQL.
@details Lee una columna sin reservar ni bloquear la fila para escritura.
@see specs/inventory/RF-05/task.md
"""
# ============================================================

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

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
