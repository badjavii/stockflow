# ============================================================
"""
@file tests/unit/inventory/test_stock.py
@author Gustavo Morales
@brief Comprueba la disponibilidad de un producto.
@details Verifica los límites sin servicios externos.
@see specs/inventory/RF-05/task.md
"""
# ============================================================

from decimal import Decimal
from unittest import TestCase
from uuid import uuid4

from app.inventory.domain.entities import Product
from app.inventory.domain.stock import has_available_stock


# ============================================================
class StockTests(TestCase):
    """
    @brief Verifica la suficiencia del saldo.
    @details La consulta debe conservar las existencias.
    """

    def test_available_stock_boundaries(self):
        """
        @brief Compara saldos con una demanda de tres unidades.
        @details Incluye saldo cero, inferior, exacto y superior.
        """
        for stock, expected in ((0, False), (2, False), (3, True), (4, True)):
            with self.subTest(stock=stock):
                product = Product(uuid4(), "Caja", Decimal("1.25"), stock)
                self.assertIs(has_available_stock(product.stock, 3), expected)
                self.assertEqual(product.stock, stock)

    def test_invalid_increment_is_unavailable(self):
        """
        @brief Rechaza incrementos inválidos.
        @details Evita aprobar cantidades nulas, negativas o no enteras.
        """
        for quantity in (0, -1, True, 1.5):
            with self.subTest(quantity=quantity):
                self.assertFalse(has_available_stock(5, quantity))
