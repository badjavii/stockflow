# ============================================================
"""
@file app/inventory/application/use_cases.py
@author Gustavo Morales
@brief Alta y consultas de productos.
@details Aplica permisos sobre la identidad verificada por Identity.
@see specs/inventory/RN-08/spec.md
"""
# ============================================================

from decimal import Decimal
from typing import Protocol
from uuid import UUID, uuid4

from app.inventory.application.ports.product_repository import ProductReader, ProductWriter
from app.inventory.domain.entities import Product
from app.inventory.domain.exceptions import ProductNotFoundError


# ============================================================
class VerifiedActor(Protocol):
    """
    @brief Identidad que consume el catálogo.
    @details El adaptador suministra los atributos de una identidad autenticada.
    """

    user_id: UUID
    role: str


def _require_catalog_access(actor: VerifiedActor) -> None:
    """@brief Restringe las consultas a los perfiles reconocidos."""
    if actor.role not in ("ADMIN", "CUSTOMER"):
        raise PermissionError("Catalog access denied")


# ============================================================
class CreateProductUseCase:
    """
    @brief Registra un producto como administrador.
    @details Asigna el identificador antes de delegar la escritura.
    """

    def __init__(self, writer: ProductWriter) -> None:
        self.writer = writer

    def execute(
        self, actor: VerifiedActor, name: str, price: Decimal, stock: int,
        description: str | None = None,
    ) -> Product:
        """
        @brief Crea y registra un producto.
        @details Comprueba el perfil antes de construir la entidad.
        @param actor Identidad autenticada.
        @param name Nombre del producto.
        @param price Precio unitario.
        @param stock Existencias iniciales.
        @param description Descripción opcional.
        @return Producto registrado.
        @exception PermissionError El actor no es administrador.
        @exception InvalidStockError Las existencias iniciales son inválidas.
        """
        if actor.role != "ADMIN":
            raise PermissionError("Only administrators can create products")
        product = Product(uuid4(), name, price, stock, description)
        self.writer.add(product)
        return product


# ============================================================
class ListProductsUseCase:
    """
    @brief Consulta el catálogo completo.
    @details Ambos perfiles reciben las mismas existencias.
    """

    def __init__(self, reader: ProductReader) -> None:
        self.reader = reader

    def execute(self, actor: VerifiedActor) -> list[Product]:
        """
        @brief Obtiene los productos disponibles en el catálogo.
        @details Incluye productos agotados.
        @param actor Identidad autenticada.
        @return Lista de productos.
        @exception PermissionError Perfil no autorizado.
        """
        _require_catalog_access(actor)
        return self.reader.list_all()


# ============================================================
class GetProductUseCase:
    """
    @brief Consulta un producto por UUID.
    @details Distingue un producto agotado de uno inexistente.
    """

    def __init__(self, reader: ProductReader) -> None:
        self.reader = reader

    def execute(self, actor: VerifiedActor, product_id: UUID) -> Product:
        """
        @brief Recupera el detalle del producto.
        @details Comprueba el permiso antes de consultar el repositorio.
        @param actor Identidad autenticada.
        @param product_id Identificador del producto.
        @return Producto con su saldo exacto.
        @exception PermissionError Perfil no autorizado.
        @exception ProductNotFoundError El producto no existe.
        """
        _require_catalog_access(actor)
        product = self.reader.get_by_id(product_id)
        if product is None:
            raise ProductNotFoundError(product_id)
        return product
