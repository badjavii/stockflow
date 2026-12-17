# ============================================================
"""
@file app/inventory/domain/exceptions.py
@author Gustavo Morales
@brief Errores de dominio del inventario.
@details Expresa las restricciones del catálogo sin depender de HTTP.
@see specs/inventory/RN-08/spec.md
"""
# ============================================================


class InvalidStockError(ValueError):
    """
    @brief Indica que el saldo de un producto es inválido.
    @details El catálogo admite únicamente unidades enteras no negativas.
    """


# ============================================================
class InvalidQuantityError(ValueError):
    """
    @brief Cantidad solicitada inválida.
    @details Solo se admiten unidades enteras positivas.
    """


class InsufficientStockError(ValueError):
    """
    @brief El producto existe pero no cubre la demanda.
    @details Identifica el producto cuyo saldo es insuficiente.
    """


class ProductNotFoundError(LookupError):
    """
    @brief Falta el producto solicitado.
    @details Distingue la ausencia de un saldo cero.
    """
