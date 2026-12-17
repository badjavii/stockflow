# ============================================================
"""
@file tests/unit/orders/test_order_confirmation_domain.py
@author Marco Girotto
@brief Pruebas unitarias de reglas de transición de confirmación en Order (RN-02, RN-05).

@see app/orders/domain/entities.py
@see specs/orders/spec.md
"""
# ============================================================

from decimal import Decimal
from uuid import uuid4

import pytest

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.domain.exceptions import AlreadyConfirmedOrderError, EmptyOrderError


# ============================================================
# Pruebas de invariantes en Order.confirm()
# ============================================================


def test_confirm_empty_order_raises_empty_order_error() -> None:
    """@brief Rechaza la confirmación de un pedido sin ítems manteniendo DRAFT."""
    order = Order(
        id=uuid4(),
        customer_id=uuid4(),
        status=OrderStatus.DRAFT,
        items=[],
    )

    with pytest.raises(EmptyOrderError):
        order.confirm()

    assert order.status == OrderStatus.DRAFT


def test_confirm_already_confirmed_order_raises_already_confirmed_error() -> None:
    """@brief Impide confirmar un pedido que ya se encuentra en CONFIRMED."""
    item = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=1,
    )

    order = Order(
        id=uuid4(),
        customer_id=uuid4(),
        status=OrderStatus.CONFIRMED,
        items=[item],
    )

    with pytest.raises(AlreadyConfirmedOrderError):
        order.confirm()

    assert order.status == OrderStatus.CONFIRMED


def test_confirm_draft_order_transitions_to_confirmed() -> None:
    """@brief Transiciona un pedido DRAFT con ítems válidos hacia CONFIRMED."""
    item = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=1,
    )

    order = Order(
        id=uuid4(),
        customer_id=uuid4(),
        status=OrderStatus.DRAFT,
        items=[item],
    )

    order.confirm()

    assert order.status == OrderStatus.CONFIRMED


def test_confirm_cancelled_order_raises_already_confirmed_error() -> None:
    """@brief Impide confirmar un pedido en estado CANCELLED."""
    item = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=1,
    )

    order = Order(
        id=uuid4(),
        customer_id=uuid4(),
        status=OrderStatus.CANCELLED,
        items=[item],
    )

    with pytest.raises(AlreadyConfirmedOrderError):
        order.confirm()

    assert order.status == OrderStatus.CANCELLED
