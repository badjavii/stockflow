# ============================================================
"""
@file tests/unit/orders/test_order_total_calculation.py
@author Marco Girotto, Javier Otero
@brief Pruebas unitarias de cálculo decimal y totales por snapshot en Orders (RN-06).

@see app/orders/domain/entities.py
@see specs/orders/spec.md
@see specs/integration/spec.md
"""
# ============================================================

from decimal import Decimal
from uuid import uuid4

import pytest

from app.orders.domain.entities import Order, OrderItem, OrderStatus
from app.orders.domain.exceptions import InvalidQuantityError


# ============================================================
# Pruebas de cálculo de subtotal y total conforme a RN-06
# ============================================================


def test_empty_order_total_is_zero() -> None:
    """@brief Un pedido sin ítems reporta total en cero."""
    order = Order(
        id=uuid4(),
        customer_id=uuid4(),
        status=OrderStatus.DRAFT,
        items=[],
    )
    assert order.calculate_subtotal() == Decimal("0.00")
    assert order.calculate_total() == Decimal("0.00")


def test_order_with_multiple_items_calculates_sum_of_prices_by_quantity() -> None:
    """@brief RN-06 suma precio unitario * cantidad en Decimal sin añadir impuestos adicionales."""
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
    assert item1.calculate_total() == Decimal("20.00")

    assert item2.calculate_subtotal() == Decimal("15.00")
    assert item2.calculate_total() == Decimal("15.00")

    assert order.calculate_subtotal() == Decimal("35.00")
    assert order.calculate_total() == Decimal("35.00")


def test_order_item_invalid_quantity() -> None:
    """@brief Rechaza la construcción de OrderItem con cantidad no positiva (RN-01)."""
    with pytest.raises(InvalidQuantityError):
        OrderItem(
            id=uuid4(),
            product_id=uuid4(),
            unit_price=Decimal("10.00"),
            quantity=0,
        )


def test_item_total_uses_historical_snapshot_without_taxes() -> None:
    """@brief Confirma que el cálculo de línea utiliza el precio snapshot sin sumar impuestos."""
    item = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=Decimal("50.00"),
        tax_rate=Decimal("0.16"),
        quantity=3,
    )

    assert item.calculate_total() == Decimal("150.00")


@pytest.mark.parametrize(
    "bad_price",
    [
        Decimal("NaN"),
        Decimal("sNaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
        Decimal("0.00"),
        Decimal("-1.00"),
        Decimal("0.001"),
        Decimal("1.999"),
        Decimal("10000000000.00"),
    ],
)
def test_order_item_rejects_invalid_or_non_representable_unit_price(bad_price: Decimal) -> None:
    """@brief Rechaza unit_price no positivo, no finito (NaN/Inf) o incompatible con Numeric(12, 2)."""
    with pytest.raises(ValueError):
        OrderItem(
            id=uuid4(),
            product_id=uuid4(),
            unit_price=bad_price,
            quantity=1,
        )


def test_order_item_accepts_max_postgresql_numeric_price() -> None:
    """@brief Acepta el límite superior exacto representable en Numeric(12, 2)."""
    item = OrderItem(
        id=uuid4(),
        product_id=uuid4(),
        unit_price=Decimal("9999999999.99"),
        quantity=1,
    )
    assert item.calculate_total() == Decimal("9999999999.99")
