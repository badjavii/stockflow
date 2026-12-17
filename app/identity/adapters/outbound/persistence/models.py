# ============================================================
"""
@file app/identity/adapters/outbound/persistence/models.py
@author Javier Otero
@brief Modelo SQLAlchemy ORM para la tabla existente users.

@details Adapta el modelo UserModel integrado previamente en develop a la
         Base declarativa común, conservando todos los atributos físicos
         (full_name, is_active, updated_at) e incorporando las restricciones
         ck_users_role y uq_users_single_admin.

@see specs/identity/plan.md
@see alembic/versions/000000000000_create_users_table.py
"""
# ============================================================

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, String, text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database import Base


def _utc_now() -> datetime:
    """Devuelve la fecha y hora actual en UTC consciente de zona horaria."""
    return datetime.now(timezone.utc)


class UserModel(Base):
    """
    @brief Modelo ORM SQLAlchemy para la tabla PostgreSQL users.

    @details Mantiene compatibilidad exacta con la tabla creada en la revisión
             000000000000 y la clave foránea orders.customer_id -> users.id.
    """

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('ADMIN', 'CUSTOMER')", name="ck_users_role"),
        Index(
            "uq_users_single_admin",
            "role",
            unique=True,
            postgresql_where=text("role = 'ADMIN'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
    )
    full_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="CUSTOMER",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        onupdate=_utc_now,
    )
