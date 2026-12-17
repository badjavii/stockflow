# ============================================================
"""
@file app/orders/adapters/inbound/http/router.py
@author Marco Girotto, Gustavo Morales, Javier Otero
@brief Enrutador HTTP consolidado del módulo Orders.

@details Expone en un único APIRouter las operaciones de creación, consulta,
         incorporación de ítems y confirmación de pedidos conectadas a
         Identity real, PostgreSQL e Inventory sin dependencias simuladas.

@see app/orders/adapters/inbound/http/items.py
@see specs/orders/spec.md
@see specs/integration/spec.md
"""
# ============================================================

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.identity.adapters.inbound.dependencies import get_current_user
from app.identity.domain.models import AuthenticatedUser, Role
from app.orders.adapters.inbound.http.items import (
    confirmation_use_case,
    create_order_use_case,
    customer_id,
    get_order_use_case,
    item_use_case,
    list_orders_use_case,
)
from app.orders.adapters.inbound.http.schemas import AddItemRequest, OrderResponse
from app.orders.application.use_cases import (
    AddItemToOrderUseCase,
    ConfirmOrderUseCase,
    CreateOrderUseCase,
    GetOrderUseCase,
    ListOrdersUseCase,
)
from app.orders.domain.entities import Order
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
# Conversión de respuesta y enrutador consolidado de pedidos
# ============================================================

## @brief Enrutador HTTP único del módulo Orders integrado con PostgreSQL e Identity.
router = APIRouter(prefix="/orders", tags=["orders"])


def _to_order_response(order: Order) -> OrderResponse:
    """
    @brief Convierte una entidad Order al esquema HTTP incluyendo el total calculado.

    @param order Entidad Order de dominio.
    @return Esquema OrderResponse serializable.
    """
    return OrderResponse(
        id=order.id,
        customer_id=order.customer_id,
        status=order.status,
        created_at=order.created_at,
        updated_at=order.updated_at,
        total=order.calculate_total(),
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


@router.post("", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
def create_order(
    user_id: UUID = Depends(customer_id),
    use_case: CreateOrderUseCase = Depends(create_order_use_case, scope="function"),
) -> OrderResponse:
    """
    @brief Crea un nuevo pedido en estado DRAFT para el cliente autenticado (RF-07).

    @param user_id Identificador UUID verificado desde require_customer.
    @param use_case Caso de uso transaccional de creación de pedidos.

    @return Representación OrderResponse del pedido recién creado.
    """
    result = use_case.execute(customer_id=user_id)
    return _to_order_response(result.order)


@router.post("/{order_id}/items", response_model=OrderResponse, status_code=status.HTTP_200_OK)
def add_item_to_order(
    order_id: UUID,
    item_data: AddItemRequest,
    user_id: UUID = Depends(customer_id),
    use_case: AddItemToOrderUseCase = Depends(item_use_case, scope="function"),
) -> OrderResponse:
    """
    @brief Agrega o incrementa un ítem dentro de un pedido DRAFT propio (RF-08).

    @param order_id Identificador UUID del pedido a modificar.
    @param item_data Carga útil de producto y cantidad.
    @param user_id Identificador UUID del cliente autenticado.
    @param use_case Caso de uso transaccional de incorporación de ítems.

    @return Representación OrderResponse del pedido actualizado.

    @exception HTTPException 400 si la cantidad es inválida, 403 si no es propietario,
                             404 si no existe el pedido, 409 si no está en DRAFT o 422
                             por producto inexistente o stock insuficiente.
    """
    try:
        result = use_case.execute(
            order_id=order_id,
            product_id=item_data.product_id,
            quantity=item_data.quantity,
            user_id=user_id,
        )
        return _to_order_response(result.order)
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
    except ProductNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Product unavailable",
        ) from error
    except InsufficientStockError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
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


@router.get("/{order_id}", response_model=OrderResponse, status_code=status.HTTP_200_OK)
def get_order(
    order_id: UUID,
    actor: Annotated[AuthenticatedUser, Depends(get_current_user)],
    use_case: GetOrderUseCase = Depends(get_order_use_case),
) -> OrderResponse:
    """
    @brief Consulta un pedido por UUID aplicando reglas de propiedad o acceso ADMIN (RF-09, RN-07).

    @param order_id Identificador UUID del pedido solicitado.
    @param actor Identidad autenticada y vigente entregada por Identity.
    @param use_case Caso de uso de consulta individual.

    @return Representación OrderResponse del pedido encontrado.

    @exception HTTPException 403 si un cliente consulta pedido ajeno o 404 si no existe.
    """
    try:
        result = use_case.execute(
            order_id=order_id,
            user_id=actor.user_id,
            is_admin=actor.role == Role.ADMIN,
        )
        return _to_order_response(result.order)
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


@router.get("", response_model=list[OrderResponse], status_code=status.HTTP_200_OK)
def list_orders(
    actor: Annotated[AuthenticatedUser, Depends(get_current_user)],
    use_case: ListOrdersUseCase = Depends(list_orders_use_case),
) -> list[OrderResponse]:
    """
    @brief Lista pedidos propios para CUSTOMER o todos los pedidos para ADMIN (RF-09, RN-07).

    @param actor Identidad autenticada y vigente entregada por Identity.
    @param use_case Caso de uso de listado por perfil.

    @return Lista de OrderResponse visibles para el solicitante.
    """
    result = use_case.execute(
        user_id=actor.user_id,
        is_admin=actor.role == Role.ADMIN,
    )
    return [_to_order_response(order) for order in result.orders]


@router.post("/{order_id}/confirm", response_model=OrderResponse, status_code=status.HTTP_200_OK)
def confirm_order(
    order_id: UUID,
    user_id: UUID = Depends(customer_id),
    use_case: ConfirmOrderUseCase = Depends(confirmation_use_case, scope="function"),
) -> OrderResponse:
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
        return _to_order_response(result.order)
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
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Product unavailable",
        ) from error
    except InsufficientStockError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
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
