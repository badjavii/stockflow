# ============================================================
"""
@file tests/unit/orders/test_order_total_calculation.py
@author Marco Girotto
@brief Pruebas unitarias de cálculo decimal y totales por snapshot en Orders (RN-06).

@see app/orders/domain/entities.py
@see specs/orders/spec.md
"""
# ============================================================

from decimal import Decimal
from uuid import uuid4

import pytest

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.domain.exceptions import InvalidQuantityError


# ============================================================
# Pruebas de cálculo de subtotal, impuestos y total
# ============================================================


def test_empty_order_total_is_zero() -> None:
    """@brief Un pedido sin ítems reporta subtotal, impuesto y total en cero."""
    order = Order(
        id=uuid4(),
        customer_id=uuid4(),
        status=OrderStatus.DRAFT,
        items=[],
    )
    assert order.calculate_subtotal() == Decimal("0.00")
    assert order.calculate_tax() == Decimal("0.00")
    assert order.calculate_total() == Decimal("0.00")


def test_order_with_multiple_items_and_tax_snapshots() -> None:
    """@brief Verifica totales individuales y acumulados respetando tasas impositivas snapshot."""
    item1 = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=Decimal("10.00"),
        tax_rate=Decimal("0.16"),
        quantity=2,
    )
    item2 = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=Decimal("15.00"),
        tax_rate=Decimal("0.00"),
        quantity=1,
    )

    order = Order(
        id=uuid4(),
        customer_id=uuid4(),
        status=OrderStatus.DRAFT,
        items=[item1, item2],
    )

    assert item1.calculate_subtotal() == Decimal("20.00")
    assert item1.calculate_tax() == Decimal("3.20")
    assert item1.calculate_total() == Decimal("23.20")

    assert item2.calculate_subtotal() == Decimal("15.00")
    assert item2.calculate_tax() == Decimal("0.00")
    assert item2.calculate_total() == Decimal("15.00")

    assert order.calculate_subtotal() == Decimal("35.00")
    assert order.calculate_tax() == Decimal("3.20")
    assert order.calculate_total() == Decimal("38.20")


def test_order_item_invalid_quantity() -> None:
    """@brief Rechaza la construcción de OrderItem con cantidad no positiva (RN-01)."""
    with pytest.raises(InvalidQuantityError):
        OrderItem(
            id=uuid4(),
            product_id=uuid4(),
            unit_price=Decimal("10.00"),
            tax_rate=Decimal("0.16"),
            quantity=0,
        )


def test_item_total_uses_historical_snapshot() -> None:
    """@brief Confirma que el cálculo de línea utiliza los valores snapshot asignados."""
    unit_price = Decimal("50.00")
    tax_rate = Decimal("0.16")

    item = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=unit_price,
        tax_rate=tax_rate,
        quantity=1,
    )

    assert item.calculate_total() == Decimal("58.00")
