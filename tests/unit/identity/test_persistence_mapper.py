# ============================================================
"""
@file tests/unit/identity/test_persistence_mapper.py
@author Javier Otero
@brief Pruebas unitarias de UserModel, Base común y UserMapper (T-ID-02).

@see specs/identity/plan.md
@see specs/identity/tasks.md
"""
# ============================================================

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.identity.adapters.outbound.persistence.mapper import UserMapper
from app.identity.adapters.outbound.persistence.models import UserModel
from app.identity.domain.models import Role, User
from app.infrastructure.database import Base, normalize_sqlalchemy_database_url


# ============================================================
# Constantes sintéticas para pruebas de mapeo
# ============================================================

## @brief Hash sintético utilizado en pruebas unitarias de mapeo.
SYNTHETIC_HASH = "$synthetic-argon2$v=19$mapper-hash"


# ============================================================
# Pruebas de modelo ORM, URL SQLAlchemy y mapeo bidireccional
# ============================================================


def test_user_model_uses_shared_base_and_declares_constraints() -> None:
    """Verifica que UserModel herede de Base común y defina restricciones esperadas."""
    assert issubclass(UserModel, Base)
    assert UserModel.__tablename__ == "users"

    constraint_names = {c.name for c in UserModel.__table__.constraints if c.name}
    index_names = {idx.name for idx in UserModel.__table__.indexes if idx.name}

    assert "ck_users_role" in constraint_names
    assert "uq_users_single_admin" in index_names


def test_normalize_sqlalchemy_database_url_selects_psycopg3_driver() -> None:
    """Normaliza URLs postgresql:// sin driver explícito hacia postgresql+psycopg://."""
    assert (
        normalize_sqlalchemy_database_url("postgresql://user:pass@db:5432/stockflow")
        == "postgresql+psycopg://user:pass@db:5432/stockflow"
    )
    assert (
        normalize_sqlalchemy_database_url("postgresql+psycopg://user:pass@db:5432/stockflow")
        == "postgresql+psycopg://user:pass@db:5432/stockflow"
    )


def test_user_mapper_round_trip_and_password_hash_mapping() -> None:
    """Verifica mapeo bidireccional completo incluyendo password_hash <-> hashed_password."""
    uid = uuid4()
    created = datetime(2026, 12, 16, 13, 0, tzinfo=timezone.utc)
    updated = datetime(2026, 12, 16, 13, 15, tzinfo=timezone.utc)

    domain_user = User(
        id=uid,
        email="  Mapper.User@Example.COM ",
        password_hash=SYNTHETIC_HASH,
        role=Role.ADMIN,
        created_at=created,
        is_active=False,
        full_name="Usuario Prueba",
        updated_at=updated,
    )

    model = UserMapper.to_model(domain_user)
    assert isinstance(model, UserModel)
    assert model.id == uid
    assert model.email == "mapper.user@example.com"
    assert model.hashed_password == SYNTHETIC_HASH
    assert model.role == "ADMIN"
    assert model.is_active is False
    assert model.full_name == "Usuario Prueba"
    assert model.created_at == created
    assert model.updated_at == updated

    restored = UserMapper.to_domain(model)
    assert restored == domain_user


def test_user_mapper_handles_optional_updated_at_and_normalizes_db_offsets_to_utc() -> None:
    """Asegura compatibilidad con NOT NULL en updated_at y conversión a UTC al leer."""
    uid = uuid4()
    created = datetime(2026, 12, 16, 13, 0, tzinfo=timezone.utc)

    domain_without_updated = User(
        id=uid,
        email="optional.ts@example.com",
        password_hash=SYNTHETIC_HASH,
        role=Role.CUSTOMER,
        created_at=created,
        updated_at=None,
    )
    model = UserMapper.to_model(domain_without_updated)
    assert model.updated_at == created

    offset_tz = timezone(timedelta(hours=-4))
    db_model = UserModel(
        id=uid,
        email="offset@example.com",
        hashed_password=SYNTHETIC_HASH,
        role="CUSTOMER",
        is_active=True,
        full_name=None,
        created_at=datetime(2026, 12, 16, 9, 0, tzinfo=offset_tz),
        updated_at=datetime(2026, 12, 16, 9, 30, tzinfo=offset_tz),
    )

    restored = UserMapper.to_domain(db_model)
    assert restored.created_at.utcoffset() == timedelta(0)
    assert restored.created_at == datetime(2026, 12, 16, 13, 0, tzinfo=timezone.utc)
    assert restored.updated_at is not None
    assert restored.updated_at.utcoffset() == timedelta(0)
    assert restored.updated_at == datetime(2026, 12, 16, 13, 30, tzinfo=timezone.utc)
