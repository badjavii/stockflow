# ============================================================
"""
@file tests/unit/inventory/test_catalog.py
@author Gustavo Morales
@brief Pruebas de aplicación para permisos y consultas del catálogo.
@details Usa identidades verificadas simuladas y dobles de los puertos.
@see specs/inventory/RN-08/task.md
"""
# ============================================================

from decimal import Decimal
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock
from uuid import UUID, uuid4

from app.inventory.application.use_cases import (
    CreateProductUseCase,
    GetProductUseCase,
    ListProductsUseCase,
    ProductNotFoundError,
)
from app.inventory.domain.entities import Product
from app.inventory.domain.exceptions import InvalidStockError


# ============================================================
class CatalogTests(TestCase):
    """
    @brief Verifica los casos de uso sin HTTP.
    @details Separa la evidencia de lectura y escritura.
    """

    def setUp(self):
        self.admin = SimpleNamespace(user_id=uuid4(), role="ADMIN")
        self.customer = SimpleNamespace(user_id=uuid4(), role="CUSTOMER")
        self.writer = Mock(spec_set=["add"])
        self.reader = Mock(spec_set=["list_all", "get_by_id"])
        self.create = CreateProductUseCase(self.writer)
        self.list_products = ListProductsUseCase(self.reader)
        self.get = GetProductUseCase(self.reader)

    def test_admin_creates_product(self):
        """
        @brief El servidor asigna el UUID.
        @details El puerto recibe el producto con los datos originales.
        """
        product = self.create.execute(self.admin, "Caja", Decimal("3.50"), 0, "Azul")
        self.assertIsInstance(product.id, UUID)
        self.assertEqual(product, Product(product.id, "Caja", Decimal("3.50"), 0, "Azul"))
        self.writer.add.assert_called_once_with(product)

    def test_customer_cannot_write(self):
        """
        @brief Deniega la creación al cliente.
        @details No se invoca la persistencia.
        """
        with self.assertRaises(PermissionError):
            self.create.execute(self.customer, "Caja", Decimal("1"), 1)
        self.writer.add.assert_not_called()

    def test_negative_stock_never_reaches_writer(self):
        """
        @brief Protege el catálogo de saldos negativos.
        @details También se valida el alta administrativa.
        """
        with self.assertRaises(InvalidStockError):
            self.create.execute(self.admin, "Caja", Decimal("1"), -1)
        self.writer.add.assert_not_called()

    def test_both_roles_read_exact_stock(self):
        """
        @brief Ambos perfiles consultan las mismas existencias.
        @details Contrasta listado y detalle con saldos positivos y cero.
        """
        for actor in (self.admin, self.customer):
            for stock in (0, 8):
                product = Product(uuid4(), "Caja", Decimal("3"), stock)
                self.reader.list_all.return_value = [product]
                self.reader.get_by_id.return_value = product
                self.assertEqual(self.list_products.execute(actor), [product])
                self.assertEqual(self.get.execute(actor, product.id), product)
                self.reader.get_by_id.assert_called_with(product.id)
                self.assertEqual(product.stock, stock)

    def test_empty_catalog_and_missing_detail(self):
        """
        @brief Distingue un listado vacío de un producto ausente.
        @details El detalle informa un error específico.
        """
        self.reader.list_all.return_value = []
        self.reader.get_by_id.return_value = None
        self.assertEqual(self.list_products.execute(self.customer), [])
        with self.assertRaises(ProductNotFoundError):
            self.get.execute(self.customer, uuid4())

    def test_unknown_role_cannot_read(self):
        """
        @brief Limita las consultas a los dos perfiles reconocidos.
        @details El rechazo precede al acceso al catálogo.
        """
        actor = SimpleNamespace(user_id=uuid4(), role="UNKNOWN")
        with self.assertRaises(PermissionError):
            self.list_products.execute(actor)
        with self.assertRaises(PermissionError):
            self.get.execute(actor, uuid4())
        self.assertFalse(self.reader.mock_calls)
