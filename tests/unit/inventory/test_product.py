# ============================================================
"""
@file tests/unit/inventory/test_product.py
@author Gustavo Morales
@brief Verifica las invariantes del producto sin infraestructura.
@details Cubre los valores del catálogo y los límites del saldo.
@see specs/inventory/RN-08/task.md
"""
# ============================================================

from dataclasses import FrozenInstanceError
from decimal import Decimal
from unittest import TestCase
from uuid import uuid4

from app.inventory.domain.entities import Product
from app.inventory.domain.exceptions import InvalidStockError


# ============================================================
class ProductTests(TestCase):
    """
    @brief Comprueba la entidad de catálogo.
    @details Aísla las reglas del dominio de la persistencia.
    """

    def test_product_preserves_catalog_values(self):
        """
        @brief Conserva el identificador y el valor decimal recibido.
        @details Admite tanto productos agotados como disponibles.
        """
        for stock, description in ((0, None), (7, "Caja de doce")):
            with self.subTest(stock=stock):
                product_id = uuid4()
                product = Product(product_id, "Lápiz", Decimal("12.30"), stock, description)
                self.assertEqual(product.id, product_id)
                self.assertEqual(product.name, "Lápiz")
                self.assertEqual(product.description, description)
                self.assertEqual(product.stock, stock)
                self.assertIsInstance(product.price, Decimal)
                self.assertEqual(str(product.price), "12.30")

    def test_invalid_stock_is_rejected(self):
        """
        @brief Rechaza saldos fuera del dominio.
        @details Los booleanos no representan cantidades aunque hereden de int.
        """
        for stock in (-1, 1.5, True, "3", None):
            with self.subTest(stock=stock), self.assertRaises(InvalidStockError):
                Product(uuid4(), "Lápiz", Decimal("1.25"), stock)

    def test_stock_cannot_bypass_validation(self):
        """
        @brief Protege las existencias después de construir el producto.
        @details Una asignación directa no debe dejar un saldo negativo.
        """
        product = Product(uuid4(), "Lápiz", Decimal("1.25"), 2)
        self.assertIsNone(product.description)
        with self.assertRaises(FrozenInstanceError):
            product.stock = -1

    def test_invalid_name_or_price_is_rejected(self):
        """@brief Rechaza nombres vacíos y precios no positivos, no finitos o fuera de Numeric(12, 2)."""
        for bad_name in ("", "   "):
            with self.subTest(name=bad_name), self.assertRaises(ValueError):
                Product(uuid4(), bad_name, Decimal("1.25"), 1)
        for bad_price in (
            Decimal("0"),
            Decimal("-1.00"),
            Decimal("NaN"),
            Decimal("sNaN"),
            Decimal("Infinity"),
            Decimal("-Infinity"),
            Decimal("0.001"),
            Decimal("1.999"),
            Decimal("10000000000.00"),
        ):
            with self.subTest(price=bad_price), self.assertRaises(ValueError):
                Product(uuid4(), "Lápiz", bad_price, 1)
        max_product = Product(uuid4(), "Máximo", Decimal("9999999999.99"), 1)
        self.assertEqual(max_product.price, Decimal("9999999999.99"))
