# ============================================================
"""
@file app/orders/adapters/inbound/http/router.py
@author Marco Girotto, Gustavo Morales
@brief Enrutadores HTTP de Orders (operaciones transaccionales y rutas en integración).

@details Define items_router para confirmación y adición de ítems conectados
         a PostgreSQL/Inventory mediante app.orders.adapters.inbound.http.items,
         junto con router que mantiene las rutas provisionales con dobles
         desarrolladas inicialmente por Marco Girotto.

@warning router emplea get_current_user_id simulado y dependencias globales de
         prueba; únicamente items_router se publica en app/main.py hasta
         completar la integración funcional pendiente.

@see app/orders/adapters/inbound/http/items.py
@see specs/orders/spec.md
@see specs/inventory/RF-05/task.md
"""
# ============================================================

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.orders.adapters.inbound.http.items import confirmation_use_case, customer_id, item_use_case
from app.orders.adapters.inbound.http.schemas import AddItemRequest, OrderResponse
from app.orders.adapters.outbound.inventory.in_memory_stock import InMemoryStockInventoryPort
from app.orders.application.ports.inventory_port import InventoryPort
from app.orders.application.ports.order_repository import OrderRepository
from app.orders.application.use_cases import (
    AddItemToOrderUseCase,
    ConfirmOrderUseCase,
    CreateOrderUseCase,
    GetOrderUseCase,
    ListOrdersUseCase,
)
from app.orders.domain.exceptions import (
    AlreadyConfirmedOrderError,
    EmptyOrderError,
    InsufficientStockError,
    InvalidQuantityError,
    OrderNotFoundError,
    ProductNotFoundError,
    UnauthorizedOrderAccessError,
)


# ============================================================
# Proveedores provisionales de dependencias para router
# ============================================================

_order_repo: OrderRepository | None = None
_inventory_port: InventoryPort | None = None
_confirm_order_use_case: ConfirmOrderUseCase | None = None
_create_order_use_case: CreateOrderUseCase | None = None
_add_item_use_case: AddItemToOrderUseCase | None = None
_get_order_use_case: GetOrderUseCase | None = None
_list_orders_use_case: ListOrdersUseCase | None = None


def get_order_repo() -> OrderRepository:
    """
    @brief Provee un repositorio simulado provisional cuando no hay inyección en pruebas.

    @warning Implementación provisional basada en unittest.mock.Mock.
    @return Instancia de OrderRepository para pruebas unitarias.
    """
    global _order_repo
    if _order_repo is None:
        from unittest.mock import Mock

        _order_repo = Mock(spec=OrderRepository)
    return _order_repo


def get_inventory_port() -> InventoryPort:
    """
    @brief Provee un adaptador en memoria provisional para pruebas aisladas.

    @return Instancia InMemoryStockInventoryPort sin conexión a base de datos.
    """
    global _inventory_port
    if _inventory_port is None:
        _inventory_port = InMemoryStockInventoryPort(initial_stock={})
    return _inventory_port


def set_order_repo_for_testing(repo: OrderRepository) -> None:
    """
    @brief Inyecta un repositorio de prueba y reinicia la caché de casos de uso.

    @param repo Implementación simulada o en memoria de OrderRepository.
    """
    global _order_repo
    _order_repo = repo
    global _confirm_order_use_case, _create_order_use_case, _add_item_use_case
    global _get_order_use_case, _list_orders_use_case
    _confirm_order_use_case = None
    _create_order_use_case = None
    _add_item_use_case = None
    _get_order_use_case = None
    _list_orders_use_case = None


def set_inventory_port_for_testing(port: InventoryPort) -> None:
    """
    @brief Inyecta un puerto de inventario de prueba y reinicia los casos de uso dependientes.

    @param port Implementación simulada de InventoryPort.
    """
    global _inventory_port
    _inventory_port = port
    global _confirm_order_use_case, _add_item_use_case
    _confirm_order_use_case = None
    _add_item_use_case = None


def get_confirm_order_use_case() -> ConfirmOrderUseCase:
    """@brief Construye o reutiliza ConfirmOrderUseCase con dependencias de prueba."""
    global _confirm_order_use_case
    if _confirm_order_use_case is None:
        _confirm_order_use_case = ConfirmOrderUseCase(
            order_repo=get_order_repo(),
            inventory_port=get_inventory_port(),
        )
    return _confirm_order_use_case


def get_create_order_use_case() -> CreateOrderUseCase:
    """@brief Construye o reutiliza CreateOrderUseCase con dependencias de prueba."""
    global _create_order_use_case
    if _create_order_use_case is None:
        _create_order_use_case = CreateOrderUseCase(order_repo=get_order_repo())
    return _create_order_use_case


def get_add_item_use_case() -> AddItemToOrderUseCase:
    """@brief Construye o reutiliza AddItemToOrderUseCase con dependencias de prueba."""
    global _add_item_use_case
    if _add_item_use_case is None:
        _add_item_use_case = AddItemToOrderUseCase(
            order_repo=get_order_repo(),
            inventory_port=get_inventory_port(),
        )
    return _add_item_use_case


def get_get_order_use_case() -> GetOrderUseCase:
    """@brief Construye o reutiliza GetOrderUseCase con dependencias de prueba."""
    global _get_order_use_case
    if _get_order_use_case is None:
        _get_order_use_case = GetOrderUseCase(order_repo=get_order_repo())
    return _get_order_use_case


def get_list_orders_use_case() -> ListOrdersUseCase:
    """@brief Construye o reutiliza ListOrdersUseCase con dependencias de prueba."""
    global _list_orders_use_case
    if _list_orders_use_case is None:
        _list_orders_use_case = ListOrdersUseCase(order_repo=get_order_repo())
    return _list_orders_use_case


def get_current_user_id() -> UUID:
    """
    @brief Devuelve un identificador UUID fijo provisional para pruebas unitarias de router.

    @warning Placeholder pendiente de sustitución por la dependencia real de Identity.
    @return Identificador UUID sintético fijo.
    """
    return UUID("550e8400-e29b-41d4-a716-446655440000")


# ============================================================
# Routers y endpoints de pedidos
# ============================================================

## @brief Enrutador provisional de creación y consultas sin conexión persistente real.
router = APIRouter(prefix="/orders", tags=["orders"])

## @brief Escrituras autenticadas con una transacción por solicitud.
items_router = APIRouter(prefix="/orders", tags=["orders"])


@items_router.post("/{order_id}/confirm", response_model=OrderResponse, status_code=200)
def confirm_order(
    order_id: UUID,
    user_id: UUID = Depends(customer_id),
    use_case: ConfirmOrderUseCase = Depends(confirmation_use_case, scope="function"),
):
    """
    @brief Confirma un pedido perteneciente al cliente autenticado descontando stock (RF-10).

    @param order_id Identificador UUID del pedido a confirmar.
    @param user_id Identificador UUID del cliente autenticado verificado.
    @param use_case Caso de uso transaccional con repositorio bloqueado e InventoryAdapter.

    @return Representación OrderResponse del pedido confirmado.

    @exception HTTPException 400 si el pedido está vacío, 403 si no es propietario,
                             404 si no existe, 409 si ya estaba confirmado o 422 si
                             falta producto o stock.
    """
    try:
        result = use_case.execute(order_id=order_id, user_id=user_id)
        return OrderResponse(
            id=result.order.id,
            customer_id=result.order.customer_id,
            status=result.order.status,
            created_at=result.order.created_at,
            updated_at=result.order.updated_at,
            items=[
                {
                    "id": item.id,
                    "product_id": item.product_id,
                    "unit_price": item.unit_price,
                    "tax_rate": item.tax_rate,
                    "quantity": item.quantity,
                }
                for item in result.order.items
            ],
        )
    except EmptyOrderError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot confirm an empty order",
        )
    except AlreadyConfirmedOrderError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order is already confirmed",
        )
    except ProductNotFoundError as error:
        raise HTTPException(422, "Product unavailable") from error
    except InsufficientStockError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )
    except OrderNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )
    except UnauthorizedOrderAccessError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not the owner of this order",
        )


@router.post("", response_model=OrderResponse, status_code=201)
def create_order(
    user_id: UUID = Depends(get_current_user_id),
    use_case: CreateOrderUseCase = Depends(get_create_order_use_case),
):
    """
    @brief Crea un nuevo pedido en estado DRAFT para el usuario suministrado (RF-07).

    @param user_id Identificador UUID provisto por la dependencia de autenticación.
    @param use_case Caso de uso de creación de pedido.

    @return Representación OrderResponse del pedido creado.
    """
    result = use_case.execute(customer_id=user_id)
    return OrderResponse(
        id=result.order.id,
        customer_id=result.order.customer_id,
        status=result.order.status,
        created_at=result.order.created_at,
        updated_at=result.order.updated_at,
        items=[
            {
                "id": item.id,
                "product_id": item.product_id,
                "unit_price": item.unit_price,
                "tax_rate": item.tax_rate,
                "quantity": item.quantity,
            }
            for item in result.order.items
        ],
    )


@items_router.post("/{order_id}/items", response_model=OrderResponse, status_code=200)
def add_item_to_order(
    order_id: UUID,
    item_data: AddItemRequest,
    user_id: UUID = Depends(customer_id),
    use_case: AddItemToOrderUseCase = Depends(item_use_case, scope="function"),
):
    """
    @brief Agrega o incrementa un ítem dentro de un pedido DRAFT propio (RF-08).

    @param order_id Identificador UUID del pedido a modificar.
    @param item_data Datos de línea (producto, cantidad, precio y tasa snapshot).
    @param user_id Identificador UUID del cliente autenticado.
    @param use_case Caso de uso transaccional de incorporación de ítems.

    @return Representación OrderResponse del pedido actualizado.

    @exception HTTPException 400 si la cantidad es inválida, 403 si no es propietario,
                             404 si no existe el pedido, 409 si no está en DRAFT o 422
                             por stock insuficiente.
    """
    try:
        result = use_case.execute(
            order_id=order_id,
            product_id=item_data.product_id,
            quantity=item_data.quantity,
            unit_price=item_data.unit_price,
            tax_rate=item_data.tax_rate,
            user_id=user_id,
        )
        return OrderResponse(
            id=result.order.id,
            customer_id=result.order.customer_id,
            status=result.order.status,
            created_at=result.order.created_at,
            updated_at=result.order.updated_at,
            items=[
                {
                    "id": item.id,
                    "product_id": item.product_id,
                    "unit_price": item.unit_price,
                    "tax_rate": item.tax_rate,
                    "quantity": item.quantity,
                }
                for item in result.order.items
            ],
        )
    except InvalidQuantityError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quantity must be greater than zero",
        )
    except AlreadyConfirmedOrderError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot add items to a non-DRAFT order",
        )
    except InsufficientStockError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )
    except OrderNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )
    except UnauthorizedOrderAccessError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not the owner of this order",
        )


@router.get("/{order_id}", response_model=OrderResponse, status_code=200)
def get_order(
    order_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    use_case: GetOrderUseCase = Depends(get_get_order_use_case),
):
    """
    @brief Consulta el detalle de un pedido verificando su propiedad (RF-09, RN-07).

    @param order_id Identificador UUID del pedido solicitado.
    @param user_id Identificador UUID del solicitante.
    @param use_case Caso de uso de consulta individual.

    @return Representación OrderResponse del pedido encontrado.

    @exception HTTPException 403 si no es propietario o 404 si el pedido no existe.
    """
    try:
        result = use_case.execute(order_id=order_id, user_id=user_id)
        return OrderResponse(
            id=result.order.id,
            customer_id=result.order.customer_id,
            status=result.order.status,
            created_at=result.order.created_at,
            updated_at=result.order.updated_at,
            items=[
                {
                    "id": item.id,
                    "product_id": item.product_id,
                    "unit_price": item.unit_price,
                    "tax_rate": item.tax_rate,
                    "quantity": item.quantity,
                }
                for item in result.order.items
            ],
        )
    except OrderNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )
    except UnauthorizedOrderAccessError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not the owner of this order",
        )


@router.get("", response_model=list[OrderResponse], status_code=200)
def list_orders(
    user_id: UUID = Depends(get_current_user_id),
    use_case: ListOrdersUseCase = Depends(get_list_orders_use_case),
):
    """
    @brief Lista los pedidos pertenecientes al usuario autenticado (RF-09, RN-07).

    @param user_id Identificador UUID del cliente solicitante.
    @param use_case Caso de uso de listado por cliente.

    @return Lista de OrderResponse asociados al cliente.
    """
    result = use_case.execute(user_id=user_id)
    return [
        OrderResponse(
            id=order.id,
            customer_id=order.customer_id,
            status=order.status,
            created_at=order.created_at,
            updated_at=order.updated_at,
            items=[
                {
                    "id": item.id,
                    "product_id": item.product_id,
                    "unit_price": item.unit_price,
                    "tax_rate": item.tax_rate,
                    "quantity": item.quantity,
                }
                for item in order.items
            ],
        )
        for order in result.orders
    ]
