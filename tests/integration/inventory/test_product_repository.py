# ============================================================
"""
@file tests/integration/inventory/test_product_repository.py
@author Gustavo Morales
@brief Pruebas de migración y persistencia del catálogo.
@details Requiere una base PostgreSQL vacía y exclusiva para estas pruebas.
@see specs/inventory/RN-08/task.md
"""
# ============================================================

import os
from decimal import Decimal
from unittest import TestCase, skipUnless
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.inventory.domain.entities import Product


# ============================================================
@skipUnless(os.getenv("INVENTORY_TEST_URL"), "Requiere PostgreSQL desechable")
class ProductRepositoryTests(TestCase):
    """
    @brief Comprueba el ciclo de vida de products.
    @details Ejecuta las migraciones en una base aislada y verifica el esquema.
    """

    def test_catalog_lifecycle(self):
        """
        @brief Migra, revierte y vuelve a migrar el catálogo.
        @details Verifica el límite transaccional y la restricción de stock.
        """
        url = os.environ["INVENTORY_TEST_URL"]
        engine = create_engine(url)
        self.addCleanup(engine.dispose)
        self.assertEqual(engine.url.database, "inventory_test")
        self.assertEqual(inspect(engine).get_table_names(), [])
        config = Config("alembic.ini")
        config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
        command.upgrade(config, "head")
        self.assertIn("products", inspect(engine).get_table_names())
        command.downgrade(config, "508bfd71d702")
        self.assertEqual(set(inspect(engine).get_table_names()),
                         {"users", "orders", "order_items", "alembic_version"})
        command.upgrade(config, "head")
        command.check(config)

        from app.inventory.adapters.outbound.persistence.repository import (
            SqlAlchemyProductRepository,
        )

        product = Product(uuid4(), "Caja", Decimal("3.50"), 0)
        with Session(engine) as session:
            repo = SqlAlchemyProductRepository(session)
            repo.add(product)
            session.rollback()
            self.assertEqual(repo.list_all(), [])
            repo.add(product)
            session.commit()

        with Session(engine) as session:
            repo = SqlAlchemyProductRepository(session)
            self.assertEqual(repo.get_by_id(product.id), product)
            self.assertIsNone(repo.get_by_id(uuid4()))
            self.assertEqual(repo.list_all(), [product])
            with self.assertRaises(IntegrityError) as error:
                session.execute(text("UPDATE products SET stock = -1"))
            self.assertEqual(error.exception.orig.sqlstate, "23514")

        from app.inventory.adapters.outbound.persistence.stock import SqlAlchemyStockReader

        stocked = Product(uuid4(), "Libro", Decimal("2.10"), 7)
        with Session(engine) as session:
            SqlAlchemyProductRepository(session).add(stocked)
            session.commit()

        for _ in range(2):
            with Session(engine) as session:
                session.execute(text("SET TRANSACTION READ ONLY"))
                reader = SqlAlchemyStockReader(session)
                self.assertIsNone(reader.get_stock(uuid4()))
                self.assertEqual(reader.get_stock(product.id), 0)
                self.assertEqual(reader.get_stock(stocked.id), 7)
