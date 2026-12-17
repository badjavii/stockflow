# ============================================================
"""
@file alembic/versions/508bfd71d702_create_orders_tables.py
@author Marco Girotto
@brief Migración que crea las tablas orders y order_items.

@details Establece el esquema relacional de pedidos con clave primaria UUID,
         referencia foránea hacia users.id, eliminación en cascada para las
         líneas e índice sobre order_id.

@see app/orders/adapters/outbound/persistence/models.py
@see specs/orders/spec.md
"""
# ============================================================

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID


## @brief Identificador de revisión para la creación de tablas de pedidos.
revision: str = "508bfd71d702"

## @brief Revisión predecesora correspondiente a la creación de users.
down_revision: Union[str, Sequence[str], None] = "000000000000"

branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    @brief Crea las tablas orders y order_items junto con el índice ix_order_items_order_id.
    """
    op.create_table(
        "orders",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("customer_id", PG_UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_table(
        "order_items",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "order_id",
            PG_UUID(as_uuid=True),
            sa.ForeignKey("orders.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("product_id", PG_UUID(as_uuid=True), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("tax_rate", sa.Numeric(5, 4), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
    )

    op.create_index("ix_order_items_order_id", "order_items", ["order_id"])


def downgrade() -> None:
    """
    @brief Elimina el índice ix_order_items_order_id y las tablas order_items y orders.

    @warning Elimina los pedidos y líneas persistidas en ambas tablas.
    """
    op.drop_index("ix_order_items_order_id", table_name="order_items")
    op.drop_table("order_items")
    op.drop_table("orders")
