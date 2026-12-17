# ============================================================
"""
@file alembic/versions/4cc759ef12bc_create_products.py
@author Gustavo Morales
@brief Crea el catálogo persistente.
@details Protege el saldo sin alterar los pedidos existentes.
@see specs/inventory/RN-08/plan.md
"""
# ============================================================

import sqlalchemy as sa
from alembic import op

## @brief Revisión del catálogo.
revision = "4cc759ef12bc"
## @brief Revisión previa de pedidos.
down_revision = "508bfd71d702"


# ============================================================
def upgrade() -> None:
    """
    @brief Crea products con clave UUID.
    @details El saldo inicial exige unidades enteras no negativas.
    """
    op.create_table(
        "products",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("price", sa.Numeric(12, 2), nullable=False),
        sa.Column("stock", sa.Integer(), nullable=False),
        sa.CheckConstraint("stock >= 0", name="ck_products_stock_nonnegative"),
    )


def downgrade() -> None:
    """
    @brief Revierte la creación del catálogo.
    @warning Elimina los productos de esta tabla.
    """
    op.drop_table("products")
