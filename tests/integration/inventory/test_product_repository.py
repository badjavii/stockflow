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
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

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
        base = make_url(url)
        self.assertEqual(base.database, "inventory_test")
        schema = "inv_lifecycle_" + uuid4().hex
        admin = create_engine(base)
        self.addCleanup(admin.dispose)
        scoped = base.update_query_dict({"options": f"-csearch_path={schema}"})
        engine = create_engine(scoped)

        def cleanup_schema() -> None:
            """@brief Libera el motor y elimina el esquema temporal de la prueba."""
            engine.dispose()
            with admin.begin() as conn:
                conn.execute(DropSchema(schema, cascade=True))

        with admin.begin() as conn:
            conn.execute(CreateSchema(schema))
        self.addCleanup(cleanup_schema)

        self.assertEqual(inspect(engine).get_table_names(), [])
        config = Config("alembic.ini")
        config.set_main_option(
            "sqlalchemy.url",
            scoped.render_as_string(hide_password=False).replace("%", "%%"),
        )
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

    def test_integrity_migration_detects_orphans_and_enforces_constraints(self):
        """
        @brief Verifica detección no destructiva de huérfanos, FK a products y CHECKs de integridad.
        """
        url = os.environ["INVENTORY_TEST_URL"]
        base = make_url(url)
        self.assertEqual(base.database, "inventory_test")
        schema = "inv_fk_" + uuid4().hex
        admin = create_engine(base)
        self.addCleanup(admin.dispose)
        scoped = base.update_query_dict({"options": f"-csearch_path={schema}"})
        engine = create_engine(scoped)

        def cleanup_schema() -> None:
            engine.dispose()
            with admin.begin() as conn:
                conn.execute(DropSchema(schema, cascade=True))

        with admin.begin() as conn:
            conn.execute(CreateSchema(schema))
        self.addCleanup(cleanup_schema)

        config = Config("alembic.ini")
        config.set_main_option(
            "sqlalchemy.url",
            scoped.render_as_string(hide_password=False).replace("%", "%%"),
        )
        command.upgrade(config, "265d677ad43e")

        # Inserta un huérfano antes de migrar: upgrade debe fallar reportándolo sin borrarlo.
        user_id, order_id, orphan_item_id, missing_product = uuid4(), uuid4(), uuid4(), uuid4()
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users(id,email,hashed_password) "
                    "VALUES (:id,'orphan.owner@example.invalid','unused')"
                ),
                {"id": user_id},
            )
            conn.execute(
                text("INSERT INTO orders(id, customer_id) VALUES (:id, :owner)"),
                {"id": order_id, "owner": user_id},
            )
            conn.execute(
                text(
                    "INSERT INTO order_items(id, order_id, product_id, unit_price, tax_rate, quantity) "
                    "VALUES (:id, :order, :product, 10.00, 0.0000, 1)"
                ),
                {"id": orphan_item_id, "order": order_id, "product": missing_product},
            )

        with self.assertRaises(RuntimeError) as ctx:
            command.upgrade(config, "head")
        self.assertIn("huérfanos", str(ctx.exception))

        # Verifica que el registro huérfano no fue eliminado automáticamente.
        with engine.connect() as conn:
            count = conn.execute(text("SELECT count(*) FROM order_items")).scalar_one()
        self.assertEqual(count, 1)

        # Limpia el dato sintético previo y verifica upgrade, downgrade, re-upgrade y CHECKs.
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM order_items WHERE id = :id"), {"id": orphan_item_id})
        command.upgrade(config, "head")
        command.check(config)

        # FK impide insertar producto inexistente en order_items (23503).
        with self.assertRaises(IntegrityError) as fk_err, engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO order_items(id, order_id, product_id, unit_price, tax_rate, quantity) "
                    "VALUES (:id, :order, :product, 10.00, 0.0000, 1)"
                ),
                {"id": uuid4(), "order": order_id, "product": uuid4()},
            )
        self.assertEqual(fk_err.exception.orig.sqlstate, "23503")

        # CHECKs impiden precio <= 0/NaN/Infinity, cantidad <= 0 y estado inválido (23514/22003).
        for bad_product_sql in (
            "INSERT INTO products(id, name, price, stock) VALUES (:id, 'BadZero', 0, 1)",
            "INSERT INTO products(id, name, price, stock) VALUES (:id, 'BadNeg', -1.00, 1)",
            "INSERT INTO products(id, name, price, stock) VALUES (:id, 'BadNaN', 'NaN'::numeric, 1)",
        ):
            with self.subTest(sql=bad_product_sql):
                with self.assertRaises(IntegrityError) as ck_price, engine.begin() as conn:
                    conn.execute(text(bad_product_sql), {"id": uuid4()})
                self.assertEqual(ck_price.exception.orig.sqlstate, "23514")

        with self.subTest(sql="BadProductInfinity"):
            with self.assertRaises((IntegrityError, DataError)) as inf_price, engine.begin() as conn:
                conn.execute(
                    text("INSERT INTO products(id, name, price, stock) VALUES (:id, 'BadInf', 'Infinity'::numeric, 1)"),
                    {"id": uuid4()},
                )
            self.assertIn(inf_price.exception.orig.sqlstate, ("23514", "22003"))

        valid_product_id = uuid4()
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO products(id, name, price, stock) "
                    "VALUES (:id, 'Valid', 10.00, 5)"
                ),
                {"id": valid_product_id},
            )

        for bad_item_sql in (
            "INSERT INTO order_items(id, order_id, product_id, unit_price, tax_rate, quantity) "
            "VALUES (:id, :order, :product, 0, 0.0000, 1)",
            "INSERT INTO order_items(id, order_id, product_id, unit_price, tax_rate, quantity) "
            "VALUES (:id, :order, :product, -1.00, 0.0000, 1)",
            "INSERT INTO order_items(id, order_id, product_id, unit_price, tax_rate, quantity) "
            "VALUES (:id, :order, :product, 'NaN'::numeric, 0.0000, 1)",
            "INSERT INTO order_items(id, order_id, product_id, unit_price, tax_rate, quantity) "
            "VALUES (:id, :order, :product, 10.00, 0.0000, 0)",
            "INSERT INTO order_items(id, order_id, product_id, unit_price, tax_rate, quantity) "
            "VALUES (:id, :order, :product, 10.00, 0.0000, -1)",
        ):
            with self.subTest(sql=bad_item_sql):
                with self.assertRaises(IntegrityError) as ck_item, engine.begin() as conn:
                    conn.execute(
                        text(bad_item_sql),
                        {"id": uuid4(), "order": order_id, "product": valid_product_id},
                    )
                self.assertEqual(ck_item.exception.orig.sqlstate, "23514")

        with self.subTest(sql="BadItemInfinity"):
            with self.assertRaises((IntegrityError, DataError)) as inf_item, engine.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO order_items(id, order_id, product_id, unit_price, tax_rate, quantity) "
                        "VALUES (:id, :order, :product, 'Infinity'::numeric, 0.0000, 1)"
                    ),
                    {"id": uuid4(), "order": order_id, "product": valid_product_id},
                )
            self.assertIn(inf_item.exception.orig.sqlstate, ("23514", "22003"))

        with self.assertRaises(IntegrityError) as ck_status, engine.begin() as conn:
            conn.execute(
                text("INSERT INTO orders(id, customer_id, status) VALUES (:id, :owner, 'INVALID')"),
                {"id": uuid4(), "owner": user_id},
            )
        self.assertEqual(ck_status.exception.orig.sqlstate, "23514")

        command.downgrade(config, "265d677ad43e")
        command.upgrade(config, "head")
        command.check(config)
