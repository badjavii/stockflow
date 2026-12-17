# ============================================================
"""
@file alembic/versions/ece841d6ab2e_add_orders_products_integrity_.py
@author Javier Otero
@brief Agrega integridad referencial entre order_items y products y CHECKs de dominio.

@details Verifica de forma no destructiva la ausencia de registros huérfanos en
         order_items antes de crear la clave foránea hacia products.id, y
         añade las restricciones CHECK justificadas por RN-01, RN-06, estados
         válidos de pedidos y precios monetarios positivos.

@see specs/integration/spec.md
@see specs/integration/plan.md
@see app/orders/adapters/outbound/persistence/models.py
@see app/inventory/adapters/outbound/persistence/models.py
"""
# ============================================================

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# ============================================================
# Identificadores de revisión Alembic
# ============================================================

## @brief Identificador de la revisión de integridad Orders–Inventory (T-INT-04).
revision: str = "ece841d6ab2e"

## @brief Revisión predecesora correspondiente al head consolidado previo.
down_revision: Union[str, Sequence[str], None] = "265d677ad43e"

branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    @brief Verifica datos existentes sin eliminar filas y aplica FK y CHECKs.

    @exception RuntimeError Si existen registros huérfanos o valores inválidos previos.
    """
    bind = op.get_bind()

    orphan_count = bind.execute(
        sa.text(
            "SELECT count(*) FROM order_items oi "
            "LEFT JOIN products p ON p.id = oi.product_id "
            "WHERE p.id IS NULL"
        )
    ).scalar_one()
    if orphan_count > 0:
        raise RuntimeError(
            f"No se puede crear fk_order_items_product_id_products: existen "
            f"{orphan_count} registros huérfanos en order_items sin eliminar datos."
        )

    invalid_checks = (
        (
            "SELECT count(*) FROM products WHERE NOT (price > 0 AND price <> 'NaN'::numeric AND price <= 9999999999.99)",
            "ck_products_price_positive",
        ),
        (
            "SELECT count(*) FROM order_items WHERE quantity <= 0",
            "ck_order_items_quantity_positive",
        ),
        (
            "SELECT count(*) FROM order_items WHERE NOT (unit_price > 0 AND unit_price <> 'NaN'::numeric AND unit_price <= 9999999999.99)",
            "ck_order_items_unit_price_positive",
        ),
        (
            "SELECT count(*) FROM orders WHERE status NOT IN ('DRAFT', 'CONFIRMED', 'CANCELLED')",
            "ck_orders_status",
        ),
    )
    for query, constraint_name in invalid_checks:
        invalid_count = bind.execute(sa.text(query)).scalar_one()
        if invalid_count > 0:
            raise RuntimeError(
                f"No se puede aplicar {constraint_name}: existen {invalid_count} "
                "registros que incumplen la restricción sin eliminar datos."
            )

    op.create_foreign_key(
        "fk_order_items_product_id_products",
        "order_items",
        "products",
        ["product_id"],
        ["id"],
    )
    op.create_check_constraint(
        "ck_orders_status",
        "orders",
        "status IN ('DRAFT', 'CONFIRMED', 'CANCELLED')",
    )
    op.create_check_constraint(
        "ck_order_items_quantity_positive",
        "order_items",
        "quantity > 0",
    )
    op.create_check_constraint(
        "ck_order_items_unit_price_positive",
        "order_items",
        "unit_price > 0 AND unit_price <> 'NaN'::numeric AND unit_price <= 9999999999.99",
    )
    op.create_check_constraint(
        "ck_products_price_positive",
        "products",
        "price > 0 AND price <> 'NaN'::numeric AND price <= 9999999999.99",
    )


def downgrade() -> None:
    """
    @brief Revierte las restricciones CHECK y la clave foránea order_items.product_id.
    """
    op.drop_constraint("ck_products_price_positive", "products", type_="check")
    op.drop_constraint("ck_order_items_unit_price_positive", "order_items", type_="check")
    op.drop_constraint("ck_order_items_quantity_positive", "order_items", type_="check")
    op.drop_constraint("ck_orders_status", "orders", type_="check")
    op.drop_constraint("fk_order_items_product_id_products", "order_items", type_="foreignkey")
