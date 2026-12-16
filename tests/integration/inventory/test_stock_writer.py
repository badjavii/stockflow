# ============================================================
"""
@file tests/integration/inventory/test_stock_writer.py
@author Gustavo Morales
@brief Verifica exclusión y atomicidad de saldos en PostgreSQL.
@details Usa sesiones independientes para observar los cambios confirmados.
@see specs/inventory/RF-06/task.md
"""
# ============================================================

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.inventory.adapters.outbound.persistence.models import ProductModel
from app.inventory.application.stock import StockOperation
from app.inventory.domain.exceptions import InsufficientStockError


def test_transactional_stock(database):
    """@brief Prueba rollback tras la primera escritura y demandas en orden inverso."""
    from app.inventory.adapters.outbound.persistence.stock import SqlAlchemyStockWriter

    a, b = sorted([uuid4(), uuid4()])
    with Session(database) as session, session.begin():
        session.add_all(ProductModel(id=i, name="Caja", price=1, stock=1) for i in (a, b))

    def balances():
        """@brief Lee desde otra transacción."""
        with Session(database) as session:
            return list(session.scalars(select(ProductModel.stock).order_by(ProductModel.id)))

    with pytest.raises(IntegrityError), Session(database) as session, session.begin():
        writer = SqlAlchemyStockWriter(session)
        assert list(writer.lock_balances([b, a])) == [a, b]
        writer.deduct({a: 1})
        assert balances() == [1, 1]
        session.execute(text("UPDATE products SET stock = -1 WHERE id = :id"), {"id": b})
    assert balances() == [1, 1]
    barrier = Barrier(2, timeout=10)

    def purchase(pair):
        """@brief Sincroniza dos consumidores sobre las mismas unidades."""
        try:
            with Session(database) as session, session.begin():
                session.execute(text("SET LOCAL lock_timeout = '5s'"))
                barrier.wait()
                with StockOperation(SqlAlchemyStockWriter(session)) as operation:
                    operation.deduct_stock([(i, 1) for i in pair])
            return True
        except InsufficientStockError:
            return False

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(purchase, [(a, b), (b, a)])) == [False, True]
    assert balances() == [0, 0]
