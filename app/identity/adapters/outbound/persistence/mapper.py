# ============================================================
"""
@file app/identity/adapters/outbound/persistence/mapper.py
@author Javier Otero
@brief Conversión bidireccional entre User (dominio) y UserModel (ORM).

@details Traduce los nombres de atributo entre dominio y persistencia
         (password_hash <-> hashed_password), garantiza marcas temporales
         coherentes con UTC al recuperar registros y asegura compatibilidad
         con columnas NOT NULL en PostgreSQL cuando updated_at sea None.

@see specs/identity/plan.md
"""
# ============================================================

from datetime import datetime, timezone

from app.identity.adapters.outbound.persistence.models import UserModel
from app.identity.domain.models import Role, User


def _to_utc(value: datetime) -> datetime:
    """Convierte una fecha recuperada de persistencia a UTC consciente de zona horaria."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class UserMapper:
    """
    @brief Mapper sin lógica de negocio entre User y UserModel.
    """

    @staticmethod
    def to_model(user: User) -> UserModel:
        """
        @brief Convierte una entidad User del dominio a UserModel SQLAlchemy.

        @param user Entidad User validada.

        @return Instancia de UserModel lista para inserción o persistencia.
        """
        return UserModel(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            hashed_password=user.password_hash,
            role=user.role.value,
            is_active=user.is_active,
            created_at=_to_utc(user.created_at),
            updated_at=_to_utc(user.updated_at or user.created_at),
        )

    @staticmethod
    def to_domain(model: UserModel) -> User:
        """
        @brief Convierte un UserModel persistido en una entidad User de dominio.

        @param model Registro ORM recuperado de PostgreSQL.

        @return Entidad User con marcas temporales normalizadas a UTC.
        """
        return User(
            id=model.id,
            email=model.email,
            password_hash=model.hashed_password,
            role=Role(model.role),
            created_at=_to_utc(model.created_at),
            is_active=model.is_active,
            full_name=model.full_name,
            updated_at=_to_utc(model.updated_at) if model.updated_at is not None else None,
        )
