from decimal import Decimal
from uuid import uuid4
import pytest

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.domain.exceptions import EmptyOrderError, AlreadyConfirmedOrderError


def test_confirm_empty_order_raises_empty_order_error() -> None:
    order = Order(
        id=uuid4(),
        customer_id=uuid4(),
        status=OrderStatus.DRAFT,
        items=[],
    )

    with pytest.raises(EmptyOrderError):
        order.confirm()

    # El estado no debe cambiar
    assert order.status == OrderStatus.DRAFT


def test_confirm_already_confirmed_order_raises_already_confirmed_error() -> None:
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

    # El estado debe permanecer CONFIRMED
    assert order.status == OrderStatus.CONFIRMED


def test_confirm_draft_order_transitions_to_confirmed() -> None:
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
    """Un pedido CANCELLED tampoco puede confirmarse."""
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