# ============================================================
"""
@file alembic/versions/265d677ad43e_merge_identity_and_inventory_heads.py
@author Javier Otero
@brief Unifica las ramas de migración de Identity e Inventory en un único head.

@details Consolida las revisiones b21ee5d4c351 (restricciones de users) y
         4cc759ef12bc (creación de products), ambas descendientes de
         508bfd71d702, sin reescribir ni alterar migraciones previas.

@see alembic/versions/b21ee5d4c351_add_users_constraints.py
@see alembic/versions/4cc759ef12bc_create_products.py
"""
# ============================================================

from typing import Sequence, Union


## @brief Identificador de la revisión de unión entre Identity e Inventory.
revision: str = "265d677ad43e"

## @brief Revisiones padre consolidadas por esta revisión de unión.
down_revision: Union[str, Sequence[str], None] = ("b21ee5d4c351", "4cc759ef12bc")

branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    @brief Mantiene sin cambios el esquema resultante de ambas ramas unificadas.
    """
    pass


def downgrade() -> None:
    """
    @brief Separa nuevamente la revisión unificada hacia sus dos revisiones padre.
    """
    pass
