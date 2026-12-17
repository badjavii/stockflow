# ============================================================
"""
@file alembic/versions/b21ee5d4c351_add_users_constraints.py
@author Javier Otero
@brief Agrega restricciones de perfiles válidos y unicidad de ADMIN en users.

@details Extiende la tabla users creada en la revisión 000000000000 sobre
         el head 508bfd71d702 incorporando ck_users_role y el índice único
         parcial uq_users_single_admin.

Revision ID: b21ee5d4c351
Revises: 508bfd71d702
Create Date: 2026-12-16 13:25:53.071561

@see specs/identity/plan.md
"""
# ============================================================

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


## @brief Identificador de la revisión Alembic.
revision: str = "b21ee5d4c351"

## @brief Revisión inmediatamente anterior en el historial único del proyecto.
down_revision: Union[str, Sequence[str], None] = "508bfd71d702"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    @brief Aplica las restricciones ck_users_role y uq_users_single_admin.
    """
    op.create_check_constraint(
        "ck_users_role",
        "users",
        "role IN ('ADMIN', 'CUSTOMER')",
    )
    op.create_index(
        "uq_users_single_admin",
        "users",
        ["role"],
        unique=True,
        postgresql_where=sa.text("role = 'ADMIN'"),
    )


def downgrade() -> None:
    """
    @brief Revierte uq_users_single_admin y ck_users_role en la tabla users.
    """
    op.drop_index(
        "uq_users_single_admin",
        table_name="users",
        postgresql_where=sa.text("role = 'ADMIN'"),
    )
    op.drop_constraint("ck_users_role", "users", type_="check")
