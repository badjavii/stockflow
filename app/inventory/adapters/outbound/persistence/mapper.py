# ============================================================
"""
@file app/inventory/adapters/outbound/persistence/mapper.py
@author Gustavo Morales
@brief Conversión entre filas y entidades.
@details Conserva UUID, precio y descripción opcional.
@see specs/inventory/RN-08/task.md
"""
# ============================================================

from app.inventory.domain.entities import Product

from .models import ProductModel


def to_domain(row: ProductModel) -> Product:
    """@brief Reconstruye el producto aplicando sus invariantes."""
    return Product(row.id, row.name, row.price, row.stock, row.description)


def to_model(product: Product) -> ProductModel:
    """@brief Crea la fila de catálogo sin adjuntarla a una sesión."""
    return ProductModel(
        id=product.id, name=product.name, description=product.description,
        price=product.price, stock=product.stock,
    )
