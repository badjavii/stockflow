# ============================================================
"""
@file app/orders/application/use_cases.py
@author Marco Girotto
@brief Casos de uso de creación, modificación, consulta y confirmación de pedidos.

@details Orquesta el acceso a OrderRepository e InventoryPort manteniendo
         independencia de FastAPI y SQLAlchemy (RNF-06, RF-07 a RF-10).

@see specs/orders/spec.md
@see specs/orders/plan.md
"""
# ============================================================

from dataclasses import dataclass
from decimal import Decimal
from typing import List
from uuid import UUID

from app.orders.application.ports.inventory_port import InventoryPort
from app.orders.application.ports.order_repository import OrderRepository
from app.orders.domain.entities import Order, OrderStatus
from app.orders.domain.exceptions import (
    AlreadyConfirmedOrderError,
    EmptyOrderError,
    InsufficientStockError,
    InvalidQuantityError,
    OrderNotFoundError,
    UnauthorizedOrderAccessError,
)


# ============================================================
# DTOs de entrada/salida y casos de uso de confirmación y creación
# ============================================================


@dataclass
class ConfirmOrderInput:
    """
    @brief Datos de entrada para solicitar la confirmación de un pedido.
    """

    order_id: UUID
    user_id: UUID


@dataclass
class ConfirmOrderOutput:
    """
    @brief Resultado retornado tras confirmar exitosamente un pedido.
    """

    order: Order


class ConfirmOrderUseCase:
    """
    @brief Confirma un pedido en borrador descontando el inventario asociado (RF-10).
    """

    def __init__(self, order_repo: OrderRepository, inventory_port: InventoryPort):
        self.order_repo = order_repo
        self.inventory_port = inventory_port

    def execute(self, order_id: UUID, user_id: UUID) -> ConfirmOrderOutput:
        """
        @brief Verifica propiedad y precondiciones, descuenta stock y confirma el pedido.

        @param order_id Identificador UUID del pedido a confirmar.
        @param user_id Identificador UUID del cliente autenticado.

        @return ConfirmOrderOutput con la entidad Order confirmada.

        @exception OrderNotFoundError Si el pedido no existe.
        @exception UnauthorizedOrderAccessError Si el usuario no es propietario (RN-07).
        @exception EmptyOrderError Si el pedido carece de ítems (RN-02).
        @exception AlreadyConfirmedOrderError Si el estado actual no es DRAFT (RN-05).
        @exception InsufficientStockError Si algún producto no tiene stock suficiente (RN-03).
        @exception ProductNotFoundError Si algún producto referenciado no existe en catálogo.
        """
        order = self.order_repo.get_by_id(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found")

        if order.customer_id != user_id:
            raise UnauthorizedOrderAccessError("User is not the owner of this order")

        # --------------------------------------------------------
        # Validación previa sin mutar estado ni confirmar inventario
        # --------------------------------------------------------
        if not order.items:
            raise EmptyOrderError("Cannot confirm an empty order")
        if order.status != OrderStatus.DRAFT:
            raise AlreadyConfirmedOrderError("Order can only be confirmed from DRAFT status")

        items = [(item.product_id, item.quantity) for item in order.items]
        self.inventory_port.deduct_stock(items)

        order.confirm()
        self.order_repo.save(order)

        return ConfirmOrderOutput(order=order)


@dataclass
class CreateOrderOutput:
    """
    @brief Resultado retornado tras inicializar un nuevo pedido en DRAFT.
    """

    order: Order


class CreateOrderUseCase:
    """
    @brief Inicializa un pedido vacío en estado DRAFT para el cliente dado (RF-07).
    """

    def __init__(self, order_repo: OrderRepository):
        self.order_repo = order_repo

    def execute(self, customer_id: UUID) -> CreateOrderOutput:
        """
        @brief Crea y persiste un pedido nuevo asignado al cliente indicado.

        @param customer_id Identificador UUID del cliente propietario.
        @return CreateOrderOutput con el pedido recién creado en DRAFT.
        """
        from datetime import datetime, timezone
        from uuid import uuid4

        now = datetime.now(timezone.utc)
        order = Order(
            id=uuid4(),
            customer_id=customer_id,
            status=OrderStatus.DRAFT,
            items=[],
            created_at=now,
            updated_at=now,
        )

        self.order_repo.save(order)
        return CreateOrderOutput(order=order)


# ============================================================
# Casos de uso de modificación y consulta de pedidos
# ============================================================


@dataclass
class AddItemToOrderInput:
    """
    @brief Datos de entrada para incorporar un producto a un pedido existente.
    """

    order_id: UUID
    product_id: UUID
    quantity: int


@dataclass
class AddItemToOrderOutput:
    """
    @brief Resultado retornado tras agregar o incrementar una línea en el pedido.
    """

    order: Order


class AddItemToOrderUseCase:
    """
    @brief Agrega o incrementa ítems sobre un pedido en estado DRAFT (RF-08).
    """

    def __init__(self, order_repo: OrderRepository, inventory_port: InventoryPort):
        self.order_repo = order_repo
        self.inventory_port = inventory_port

    def execute(
        self,
        order_id: UUID,
        product_id: UUID,
        quantity: int,
        user_id: UUID,
    ) -> AddItemToOrderOutput:
        """
        @brief Valida propiedad, estado, precio autoritativo y disponibilidad acumulada.

        @param order_id Identificador UUID del pedido destino.
        @param product_id Identificador UUID del producto a incorporar.
        @param quantity Cantidad positiva solicitada (RN-01).
        @param user_id Identificador UUID del usuario solicitante.

        @return AddItemToOrderOutput con el pedido actualizado.

        @exception OrderNotFoundError Si el pedido no existe.
        @exception UnauthorizedOrderAccessError Si el usuario no es propietario (RN-07).
        @exception InvalidQuantityError Si quantity es menor o igual a cero (RN-01).
        @exception AlreadyConfirmedOrderError Si el pedido no está en DRAFT (RN-05).
        @exception ProductNotFoundError Si el producto no existe en catálogo.
        @exception InsufficientStockError Si el stock no cubre la cantidad acumulada en el pedido.
        """
        order = self.order_repo.get_by_id(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found")

        if order.customer_id != user_id:
            raise UnauthorizedOrderAccessError("User is not the owner of this order")

        if type(quantity) is not int or quantity <= 0:
            raise InvalidQuantityError("Quantity must be greater than zero")

        if order.status != OrderStatus.DRAFT:
            raise AlreadyConfirmedOrderError("Cannot add items to a non-DRAFT order")

        unit_price = self.inventory_port.get_unit_price(product_id)
        existing_quantity = sum(
            item.quantity for item in order.items if item.product_id == product_id
        )
        accumulated_quantity = existing_quantity + quantity

        if not self.inventory_port.check_availability(product_id, accumulated_quantity):
            raise InsufficientStockError(f"Insufficient stock for product {product_id}")

        order.add_item(
            product_id=product_id,
            quantity=quantity,
            unit_price=unit_price,
        )

        self.order_repo.save(order)
        return AddItemToOrderOutput(order=order)


@dataclass
class GetOrderOutput:
    """
    @brief Resultado retornado al consultar un pedido individual.
    """

    order: Order


class GetOrderUseCase:
    """
    @brief Recupera el detalle de un pedido verificando propiedad o rol ADMIN (RF-09, RN-07).
    """

    def __init__(self, order_repo: OrderRepository):
        self.order_repo = order_repo

    def execute(
        self,
        order_id: UUID,
        user_id: UUID,
        *,
        is_admin: bool = False,
    ) -> GetOrderOutput:
        """
        @brief Obtiene un pedido existente validando propiedad de cliente o acceso ADMIN.

        @param order_id Identificador UUID del pedido consultado.
        @param user_id Identificador UUID del solicitante autenticado.
        @param is_admin Indica si el actor posee perfil ADMIN autorizado para lectura global.

        @return GetOrderOutput con la entidad Order encontrada.

        @exception OrderNotFoundError Si el pedido no existe.
        @exception UnauthorizedOrderAccessError Si un cliente intenta consultar un pedido ajeno (RN-07).
        """
        order = self.order_repo.get_by_id(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found")

        if not is_admin and order.customer_id != user_id:
            raise UnauthorizedOrderAccessError("User is not the owner of this order")

        return GetOrderOutput(order=order)


@dataclass
class ListOrdersOutput:
    """
    @brief Resultado retornado al listar los pedidos visibles para el actor.
    """

    orders: List[Order]


class ListOrdersUseCase:
    """
    @brief Lista pedidos propios para CUSTOMER o todos los pedidos para ADMIN (RF-09, RN-07).
    """

    def __init__(self, order_repo: OrderRepository):
        self.order_repo = order_repo

    def execute(self, user_id: UUID, *, is_admin: bool = False) -> ListOrdersOutput:
        """
        @brief Consulta los pedidos permitidos según el perfil del actor.

        @param user_id Identificador UUID del solicitante autenticado.
        @param is_admin Indica si debe retornarse la colección completa del sistema.
        @return ListOrdersOutput con los pedidos visibles para el perfil.
        """
        orders = self.order_repo.list_all() if is_admin else self.order_repo.list_by_customer(user_id)
        return ListOrdersOutput(orders=orders)
