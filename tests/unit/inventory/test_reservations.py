# ============================================================
"""
@file tests/unit/inventory/test_reservations.py
@author Gustavo Morales
@brief Verifica reservas de una sola operación.
@details Simula el puerto transaccional sin infraestructura.
@see specs/inventory/RF-06/task.md
"""
# ============================================================

from unittest import TestCase
from unittest.mock import Mock
from uuid import uuid4

from app.inventory.application.stock import StockOperation
from app.inventory.domain.exceptions import InsufficientStockError, ProductNotFoundError


class ReservationTests(TestCase):
    """
    @brief Comprueba el alcance de las reservas.
    @details Verifica el lote entregado al puerto y los rechazos sin escrituras.
    """

    def setUp(self):
        self.a, self.b = uuid4(), uuid4()
        self.store = Mock(spec_set=["lock_balances", "deduct"])
        self.store.lock_balances.return_value = {self.a: 5, self.b: 2}

    def test_repeat_and_release(self):
        """@brief Repetir una reserva o liberación no altera el saldo persistido."""
        with StockOperation(self.store) as operation:
            operation.reserve(self.a, 4)
            operation.reserve(self.a, 4)
            with self.assertRaises(InsufficientStockError):
                operation.reserve(self.a, 2)
            operation.release(self.a, 4)
            operation.release(self.a, 4)
            operation.reserve(self.a, 5)
        self.store.deduct.assert_not_called()
        with self.assertRaises(RuntimeError):
            operation.reserve(self.a, 1)

    def test_consolidate_and_consume_once(self):
        """@brief Consolida líneas antes de consumir una reserva existente."""
        with StockOperation(self.store) as operation:
            operation.reserve(self.a, 4)
            operation.deduct_stock([(self.a, 2), (self.b, 1), (self.a, 2)])
            with self.assertRaises(RuntimeError):
                operation.deduct_stock([(self.a, 4)])
        self.store.deduct.assert_called_once_with({self.a: 4, self.b: 1})

    def test_no_partial_write(self):
        """@brief Distingue producto ausente y saldo insuficiente."""
        for product, error in ((uuid4(), ProductNotFoundError), (self.b, InsufficientStockError)):
            with StockOperation(self.store) as operation, self.assertRaises(error):
                operation.deduct_stock([(self.a, 1), (product, 3)])
        self.store.deduct.assert_not_called()

    def test_failed_operation_is_isolated(self):
        """@brief Propaga el fallo y descarta las reservas al salir."""
        self.store.deduct.side_effect = ConnectionError
        with self.assertRaises(ConnectionError), StockOperation(self.store) as operation:
            operation.reserve(self.a, 3)
            operation.deduct_stock([(self.a, 3)])
        with StockOperation(self.store) as fresh:
            fresh.reserve(self.a, 5)

    def test_multiple_reservations_cover_one_batch(self):
        """@brief Las reservas parciales del mismo lote no duplican la demanda."""
        with StockOperation(self.store) as operation:
            operation.reserve(self.a, 2)
            operation.reserve(self.a, 3)
            operation.deduct_stock([(self.a, 2), (self.a, 3)])
        self.store.deduct.assert_called_once_with({self.a: 5})
