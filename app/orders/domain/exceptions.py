# ============================================================
"""
@file app/orders/domain/exceptions.py
@author Marco Girotto
@brief Excepciones de dominio del módulo Orders.

@details Modela los errores de negocio para cantidades, estado de pedidos,
         propiedad de cliente e insuficiencia o ausencia de stock sin
         acoplarse a códigos HTTP ni a la capa de persistencia (RNF-06).

@see specs/orders/spec.md
"""
# ============================================================


class OrderDomainError(Exception):
    """
    @brief Excepción base para errores de negocio del módulo Orders.
    """


class InvalidQuantityError(OrderDomainError):
    """
    @brief Se lanza cuando la cantidad solicitada es menor o igual a cero (RN-01).
    """


class EmptyOrderError(OrderDomainError):
    """
    @brief Se lanza al intentar confirmar un pedido sin elementos (RN-02).
    """


class AlreadyConfirmedOrderError(OrderDomainError):
    """
    @brief Se lanza al intentar modificar o reconfirmar un pedido que no está en DRAFT (RN-05).
    """


class OrderNotFoundError(OrderDomainError):
    """
    @brief Se lanza cuando el identificador del pedido no existe en persistencia.
    """


class UnauthorizedOrderAccessError(OrderDomainError):
    """
    @brief Se lanza cuando el actor autenticado no es propietario del pedido (RN-07).
    """


class InsufficientStockError(OrderDomainError):
    """
    @brief Se lanza cuando el inventario disponible no cubre la demanda solicitada (RN-03).
    """


class ProductNotFoundError(OrderDomainError):
    """
    @brief Se lanza cuando un producto referenciado no existe en el catálogo de Inventory.
    """
