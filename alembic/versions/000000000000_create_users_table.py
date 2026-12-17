# ============================================================
"""
@file alembic/versions/000000000000_create_users_table.py
@author Marco Girotto
@brief Migración inicial que crea la tabla base de usuarios (users).

@details Define las columnas fundamentales de identidad y estado requeridas
         como referencia por la clave foránea orders.customer_id.

@see alembic/versions/508bfd71d702_create_orders_tables.py
@see specs/identity/plan.md
"""
# ============================================================

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID as PG_UUID


## @brief Identificador de revisión inicial para la tabla users.
revision: str = "000000000000"

## @brief Revisión base sin predecesora en el historial de Alembic.
down_revision: Union[str, Sequence[str], None] = None

branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    @brief Crea la tabla users con identificador UUID y correo único.
    """
    op.create_table(
        "users",
        sa.Column("id", PG_UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(length=255), nullable=True),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="CUSTOMER"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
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


def downgrade() -> None:
    """
    @brief Elimina la tabla users revertiendo la migración inicial.

    @warning Elimina todos los usuarios persistidos en la base de datos.
    """
    op.drop_table("users")
