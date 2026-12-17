# ============================================================
"""
@file tests/unit/inventory/test_availability.py
@author Gustavo Morales
@brief Verifica disponibilidad y demanda.
@details Aísla los puertos de lectura y la validación del pedido.
@see specs/inventory/RF-05/task.md
@see specs/inventory/RF-06/task.md
"""
# ============================================================

from decimal import Decimal
from unittest import TestCase
from unittest.mock import Mock
from uuid import uuid4

from app.inventory.application.availability import AvailabilityService
from app.inventory.domain.exceptions import (
    InsufficientStockError, InvalidQuantityError, ProductNotFoundError,
)
from app.inventory.domain.stock import consolidate_demand, validate_demand
from app.orders.application.use_cases import AddItemToOrderUseCase
from app.orders.domain.exceptions import InvalidQuantityError as OrderQuantityError


# ============================================================
class AvailabilityTests(TestCase):
    """
    @brief Valida los límites del contrato de lectura.
    @details Distingue ausencia y fallos técnicos.
    """

    def setUp(self):
        self.reader = Mock(spec_set=["get_stock", "get_price"])
        self.service = AvailabilityService(self.reader)
        self.product = uuid4()

    def test_availability(self):
        """@brief Comprueba ausencia, insuficiencia, igualdad y excedente."""
        for stock, result in ((None, False), (0, False), (1, False), (2, True), (3, True)):
            self.reader.get_stock.return_value = stock
            self.assertIs(self.service.check_availability(self.product, 2), result)
            self.reader.get_stock.assert_called_with(self.product)

    def test_connection_failure(self):
        """@brief Propaga el error de conexión al consumidor."""
        self.reader.get_stock.side_effect = ConnectionError
        with self.assertRaises(ConnectionError):
            self.service.check_availability(self.product, 1)

    def test_orders_rejects_invalid_quantity_before_read(self):
        """@brief Verifica que Orders bloquee cantidades no positivas antes de leer."""
        repo = Mock()
        actor = uuid4()
        repo.get_by_id.return_value.customer_id = actor
        use_case = AddItemToOrderUseCase(repo, self.service)
        for quantity in (0, -1):
            with self.assertRaises(OrderQuantityError):
                use_case.execute(uuid4(), self.product, quantity, actor)
        self.reader.get_stock.assert_not_called()

    def test_get_unit_price_returns_price_or_raises_not_found(self):
        """@brief Obtiene el precio unitario del catálogo o rechaza producto ausente."""
        self.reader.get_price.return_value = Decimal("12.50")
        self.assertEqual(self.service.get_unit_price(self.product), Decimal("12.50"))
        self.reader.get_price.return_value = None
        with self.assertRaises(ProductNotFoundError):
            self.service.get_unit_price(self.product)


# ============================================================
class DemandTests(TestCase):
    """
    @brief Verifica la demanda por producto.
    @details Comprueba todas las líneas antes de cualquier escritura.
    """

    def test_exact_demand(self):
        """@brief Consolida líneas idénticas sin modificar los saldos."""
        a, b = uuid4(), uuid4()
        demand = consolidate_demand([(a, 2), (b, 1), (a, 2)])
        self.assertEqual(demand, {a: 4, b: 1})
        stock = {a: 4, b: 1}
        validate_demand(demand, stock)
        self.assertEqual(stock, {a: 4, b: 1})

    def test_invalid_line_cannot_be_hidden(self):
        """@brief Rechaza cantidades inválidas antes de la suma."""
        product = uuid4()
        for invalid in (0, -1, True, 1.5):
            with self.subTest(quantity=invalid), self.assertRaises(InvalidQuantityError):
                consolidate_demand([(product, 3), (product, invalid)])

    def test_last_product_fails_without_mutation(self):
        """@brief Distingue saldo insuficiente de producto inexistente."""
        a, b = uuid4(), uuid4()
        for stock, error in (({a: 2, b: 1}, InsufficientStockError), ({a: 2}, ProductNotFoundError)):
            original = stock.copy()
            with self.assertRaises(error):
                validate_demand({a: 2, b: 2}, stock)
            self.assertEqual(stock, original)
