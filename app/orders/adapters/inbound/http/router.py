"""Router para endpoints de pedidos."""
from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.orders.adapters.inbound.http.items import confirmation_use_case, customer_id, item_use_case
from app.orders.domain.exceptions import (
    EmptyOrderError,
    AlreadyConfirmedOrderError,
    InsufficientStockError,
    OrderNotFoundError,
    ProductNotFoundError,
    UnauthorizedOrderAccessError,
    InvalidQuantityError,
)

from app.orders.application.ports.order_repository import OrderRepository
from app.orders.application.ports.inventory_port import InventoryPort
from app.orders.application.use_cases import (
    ConfirmOrderUseCase,
    CreateOrderUseCase,
    AddItemToOrderUseCase,
    GetOrderUseCase,
    ListOrdersUseCase,
)
from app.orders.adapters.outbound.persistence.repository import SqlAlchemyOrderRepository
from app.orders.adapters.outbound.inventory.in_memory_stock import InMemoryStockInventoryPort
from app.orders.adapters.inbound.http.schemas import OrderResponse, AddItemRequest

# Nota: Esta es una versión simplificada para pruebas.
# En producción, los adapters deberían inyectarse vía dependencias o container.

# Mock global para DI (en producción usar Depends con container)
_order_repo: OrderRepository | None = None
_inventory_port: InventoryPort | None = None
_confirm_order_use_case: ConfirmOrderUseCase | None = None
_create_order_use_case: CreateOrderUseCase | None = None
_add_item_use_case: AddItemToOrderUseCase | None = None
_get_order_use_case: GetOrderUseCase | None = None
_list_orders_use_case: ListOrdersUseCase | None = None


def get_order_repo() -> OrderRepository:
    """Obtiene el repositorio de pedidos."""
    global _order_repo
    if _order_repo is None:
        # En producción: Session = Depends(get_db_session)
        # Aquí usamos un mock simple
        from unittest.mock import Mock
        _order_repo = Mock(spec=OrderRepository)
    return _order_repo


def get_inventory_port() -> InventoryPort:
    """Obtiene el puerto de inventario."""
    global _inventory_port
    if _inventory_port is None:
        # En producción: InventoryPort = Depends(get_inventory_adapter)
        # Aquí usamos el fake en memoria para pruebas
        _inventory_port = InMemoryStockInventoryPort(initial_stock={})
    return _inventory_port


def set_order_repo_for_testing(repo: OrderRepository) -> None:
    """Permite inyectar un repositorio para pruebas."""
    global _order_repo
    _order_repo = repo
    # Resetear casos de uso para que usen el nuevo repo
    global _confirm_order_use_case, _create_order_use_case, _add_item_use_case, _get_order_use_case, _list_orders_use_case
    _confirm_order_use_case = None
    _create_order_use_case = None
    _add_item_use_case = None
    _get_order_use_case = None
    _list_orders_use_case = None


def set_inventory_port_for_testing(port: InventoryPort) -> None:
    """Permite inyectar un puerto de inventario para pruebas."""
    global _inventory_port
    _inventory_port = port
    # Resetear casos de uso que usan inventario
    global _confirm_order_use_case, _add_item_use_case
    _confirm_order_use_case = None
    _add_item_use_case = None


def get_confirm_order_use_case() -> ConfirmOrderUseCase:
    """Obtiene el caso de uso de confirmación."""
    global _confirm_order_use_case
    if _confirm_order_use_case is None:
        _confirm_order_use_case = ConfirmOrderUseCase(
            order_repo=get_order_repo(),
            inventory_port=get_inventory_port()
        )
    return _confirm_order_use_case


def get_create_order_use_case() -> CreateOrderUseCase:
    """Obtiene el caso de uso de creación."""
    global _create_order_use_case
    if _create_order_use_case is None:
        _create_order_use_case = CreateOrderUseCase(
            order_repo=get_order_repo()
        )
    return _create_order_use_case


def get_add_item_use_case() -> AddItemToOrderUseCase:
    """Obtiene el caso de uso de agregar ítem."""
    global _add_item_use_case
    if _add_item_use_case is None:
        _add_item_use_case = AddItemToOrderUseCase(
            order_repo=get_order_repo(),
            inventory_port=get_inventory_port()
        )
    return _add_item_use_case


def get_get_order_use_case() -> GetOrderUseCase:
    """Obtiene el caso de uso de consultar pedido."""
    global _get_order_use_case
    if _get_order_use_case is None:
        _get_order_use_case = GetOrderUseCase(
            order_repo=get_order_repo()
        )
    return _get_order_use_case


def get_list_orders_use_case() -> ListOrdersUseCase:
    """Obtiene el caso de uso de listar pedidos."""
    global _list_orders_use_case
    if _list_orders_use_case is None:
        _list_orders_use_case = ListOrdersUseCase(
            order_repo=get_order_repo()
        )
    return _list_orders_use_case


def get_current_user_id() -> UUID:
    """Mock de usuario autenticado. En producción validate JWT."""
    # Placeholder - en producción extraer del token JWT
    return UUID("550e8400-e29b-41d4-a716-446655440000")


# Router con prefijo /orders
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
    Confirma un pedido (solo si pertenece al usuario autenticado).
    
    - **order_id**: UUID del pedido a confirmar.
    - **user_id**: Extraído del JWT (en producción).
    
    Estados posibles:
    - 200 OK: Pedido confirmado.
    - 400 Bad Request: Pedido vacío (EmptyOrderError).
    - 403 Forbidden: Usuario no autorizado (UnauthorizedOrderAccessError).
    - 404 Not Found: Pedido no existe (OrderNotFoundError).
    - 409 Conflict: Ya confirmado (AlreadyConfirmedOrderError).
    - 422 Unprocessable Entity: Producto ausente o stock insuficiente (InsufficientStockError).
    """
    try:
        result = use_case.execute(order_id=order_id, user_id=user_id)
        from app.orders.adapters.inbound.http.schemas import OrderResponse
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
            detail="Cannot confirm an empty order"
        )
    except AlreadyConfirmedOrderError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order is already confirmed"
        )
    except ProductNotFoundError as error:
        raise HTTPException(422, "Product unavailable") from error
    except InsufficientStockError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except OrderNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )
    except UnauthorizedOrderAccessError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not the owner of this order"
        )


@router.post("", response_model=OrderResponse, status_code=201)
def create_order(
    user_id: UUID = Depends(get_current_user_id),
    use_case: CreateOrderUseCase = Depends(get_create_order_use_case),
):
    """
    Crea un nuevo pedido en estado DRAFT para el cliente autenticado.
    
    - **user_id**: Extraído del JWT (en producción).
    
    Estados posibles:
    - 201 Created: Pedido creado en estado DRAFT.
    - 401 Unauthorized: No autenticado (en producción con JWT real).
    """
    result = use_case.execute(customer_id=user_id)
    from app.orders.adapters.inbound.http.schemas import OrderResponse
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
    Agrega un ítem a un pedido (solo si pertenece al usuario y está en DRAFT).
    
    - **order_id**: UUID del pedido.
    - **product_id**: UUID del producto.
    - **quantity**: Cantidad (> 0, RN-01).
    - **unit_price**: Precio unitario (snapshot).
    - **tax_rate**: Tasa de impuesto (snapshot).
    - **user_id**: Extraído del JWT (en producción).
    
    Estados posibles:
    - 200 OK: Ítem agregado, pedido actualizado.
    - 400 Bad Request: Cantidad inválida (InvalidQuantityError).
    - 403 Forbidden: Usuario no autorizado (UnauthorizedOrderAccessError).
    - 404 Not Found: Pedido no existe (OrderNotFoundError).
    - 409 Conflict: Pedido no está en DRAFT (AlreadyConfirmedOrderError).
    - 422 Unprocessable Entity: Stock insuficiente (InsufficientStockError).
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
        from app.orders.adapters.inbound.http.schemas import OrderResponse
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
            detail="Quantity must be greater than zero"
        )
    except AlreadyConfirmedOrderError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot add items to a non-DRAFT order"
        )
    except InsufficientStockError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e)
        )
    except OrderNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )
    except UnauthorizedOrderAccessError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not the owner of this order"
        )


@router.get("/{order_id}", response_model=OrderResponse, status_code=200)
def get_order(
    order_id: UUID,
    user_id: UUID = Depends(get_current_user_id),
    use_case: GetOrderUseCase = Depends(get_get_order_use_case),
):
    """
    Consulta un pedido propio (RN-07).
    
    - **order_id**: UUID del pedido.
    - **user_id**: Extraído del JWT (en producción).
    
    Estados posibles:
    - 200 OK: Pedido encontrado.
    - 403 Forbidden: Usuario no autorizado (UnauthorizedOrderAccessError).
    - 404 Not Found: Pedido no existe (OrderNotFoundError).
    """
    try:
        result = use_case.execute(order_id=order_id, user_id=user_id)
        from app.orders.adapters.inbound.http.schemas import OrderResponse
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
            detail="Order not found"
        )
    except UnauthorizedOrderAccessError:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User is not the owner of this order"
        )


@router.get("", response_model=list[OrderResponse], status_code=200)
def list_orders(
    user_id: UUID = Depends(get_current_user_id),
    use_case: ListOrdersUseCase = Depends(get_list_orders_use_case),
):
    """
    Lista todos los pedidos del cliente autenticado (RN-07).
    
    - **user_id**: Extraído del JWT (en producción).
    
    Estados posibles:
    - 200 OK: Lista de pedidos (puede ser vacía).
    - 401 Unauthorized: No autenticado (en producción con JWT real).
    """
    result = use_case.execute(user_id=user_id)
    from app.orders.adapters.inbound.http.schemas import OrderResponse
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
