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
        from datetime import datetime
        from uuid import uuid4

        order = Order(
            id=uuid4(),
            customer_id=customer_id,
            status=OrderStatus.DRAFT,
            items=[],
            created_at=datetime.now(),
            updated_at=datetime.now(),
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
    unit_price: Decimal
    tax_rate: Decimal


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
        unit_price: Decimal,
        tax_rate: Decimal,
        user_id: UUID,
    ) -> AddItemToOrderOutput:
        """
        @brief Valida propiedad, estado y disponibilidad y agrega el ítem al pedido.

        @param order_id Identificador UUID del pedido destino.
        @param product_id Identificador UUID del producto a incorporar.
        @param quantity Cantidad positiva solicitada (RN-01).
        @param unit_price Precio unitario asignado para el snapshot de línea.
        @param tax_rate Tasa impositiva asignada para el snapshot de línea.
        @param user_id Identificador UUID del usuario solicitante.

        @return AddItemToOrderOutput con el pedido actualizado.

        @exception OrderNotFoundError Si el pedido no existe.
        @exception UnauthorizedOrderAccessError Si el usuario no es propietario (RN-07).
        @exception InvalidQuantityError Si quantity es menor o igual a cero (RN-01).
        @exception AlreadyConfirmedOrderError Si el pedido no está en DRAFT (RN-05).
        @exception InsufficientStockError Si el puerto indica falta de disponibilidad.
        """
        order = self.order_repo.get_by_id(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found")

        if order.customer_id != user_id:
            raise UnauthorizedOrderAccessError("User is not the owner of this order")

        if quantity <= 0:
            raise InvalidQuantityError("Quantity must be greater than zero")

        if order.status != OrderStatus.DRAFT:
            raise AlreadyConfirmedOrderError("Cannot add items to a non-DRAFT order")

        if not self.inventory_port.check_availability(product_id, quantity):
            raise InsufficientStockError(f"Insufficient stock for product {product_id}")

        order.add_item(
            product_id=product_id,
            quantity=quantity,
            unit_price=unit_price,
            tax_rate=tax_rate,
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
    @brief Recupera el detalle de un pedido verificando su propiedad (RF-09, RN-07).
    """

    def __init__(self, order_repo: OrderRepository):
        self.order_repo = order_repo

    def execute(self, order_id: UUID, user_id: UUID) -> GetOrderOutput:
        """
        @brief Obtiene un pedido existente validando que pertenezca al solicitante.

        @param order_id Identificador UUID del pedido consultado.
        @param user_id Identificador UUID del cliente autenticado.

        @return GetOrderOutput con la entidad Order encontrada.

        @exception OrderNotFoundError Si el pedido no existe.
        @exception UnauthorizedOrderAccessError Si el usuario no es el propietario (RN-07).
        """
        order = self.order_repo.get_by_id(order_id)
        if order is None:
            raise OrderNotFoundError(f"Order {order_id} not found")

        if order.customer_id != user_id:
            raise UnauthorizedOrderAccessError("User is not the owner of this order")

        return GetOrderOutput(order=order)


@dataclass
class ListOrdersOutput:
    """
    @brief Resultado retornado al listar los pedidos de un cliente.
    """

    orders: List[Order]


class ListOrdersUseCase:
    """
    @brief Lista los pedidos pertenecientes al cliente autenticado (RF-09, RN-07).
    """

    def __init__(self, order_repo: OrderRepository):
        self.order_repo = order_repo

    def execute(self, user_id: UUID) -> ListOrdersOutput:
        """
        @brief Consulta todos los pedidos asociados al identificador user_id.

        @param user_id Identificador UUID del cliente propietario.
        @return ListOrdersOutput con la colección de pedidos del cliente.
        """
        orders = self.order_repo.list_by_customer(user_id)
        return ListOrdersOutput(orders=orders)
