# ============================================================
"""
@file tests/integration/identity/test_user_repository.py
@author Javier Otero
@brief Pruebas de integración en PostgreSQL 17 para persistencia, migraciones y concurrencia (T-ID-02).

@see specs/identity/spec.md
@see specs/identity/plan.md
@see specs/identity/tasks.md
"""
# ============================================================

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
from threading import Barrier
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import Engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.identity.adapters.outbound.persistence.models import UserModel
from app.identity.adapters.outbound.persistence.user_repository import SqlAlchemyUserRepository
from app.identity.domain.exceptions import (
    AdminBootstrapConflictError,
    EmailAlreadyExistsError,
    IdentityPersistenceError,
)
from app.identity.domain.models import Role, User
from app.infrastructure.database import session_scope


# ============================================================
# Constantes sintéticas y utilidades para integración
# ============================================================

## @brief Hash sintético utilizado en pruebas de persistencia sin Argon2 real.
SYNTHETIC_HASH = "$synthetic-argon2$v=19$postgres-integration"


def _make_user(
    *,
    email: str,
    role: Role = Role.CUSTOMER,
    is_active: bool = True,
    full_name: str | None = None,
) -> User:
    return User(
        id=uuid4(),
        email=email,
        password_hash=SYNTHETIC_HASH,
        role=role,
        created_at=datetime(2026, 12, 16, 13, 20, tzinfo=timezone.utc),
        is_active=is_active,
        full_name=full_name,
    )


# ============================================================
# Pruebas de migración Alembic y compatibilidad con Orders
# ============================================================


def test_alembic_upgrade_downgrade_and_orders_compatibility(
    pg_engine: Engine,
    alembic_config: Config,
) -> None:
    """Verifica downgrade/upgrade de la nueva migración y coexistencia con Orders."""
    command.downgrade(alembic_config, "508bfd71d702")
    inspector_before = inspect(pg_engine)
    assert "users" in inspector_before.get_table_names()
    assert "orders" in inspector_before.get_table_names()
    assert "order_items" in inspector_before.get_table_names()

    index_names_before = {idx["name"] for idx in inspector_before.get_indexes("users")}
    assert "uq_users_single_admin" not in index_names_before

    command.upgrade(alembic_config, "head")
    inspector_after = inspect(pg_engine)
    assert "users" in inspector_after.get_table_names()
    assert "orders" in inspector_after.get_table_names()
    assert "order_items" in inspector_after.get_table_names()

    check_names = {c["name"] for c in inspector_after.get_check_constraints("users")}
    index_names_after = {idx["name"] for idx in inspector_after.get_indexes("users")}
    orders_fks = inspector_after.get_foreign_keys("orders")

    assert "ck_users_role" in check_names
    assert "uq_users_single_admin" in index_names_after
    assert any(
        fk["referred_table"] == "users"
        and fk["referred_columns"] == ["id"]
        and fk["constrained_columns"] == ["customer_id"]
        for fk in orders_fks
    )


def test_alembic_and_engine_use_same_isolated_connection_without_mutating_env(
    pg_engine: Engine,
    alembic_config: Config,
    isolated_test_database_url: str,
) -> None:
    """Comprueba que Alembic y el Engine compartan la URL aislada sin mutar DATABASE_URL."""
    configured_alembic_url = alembic_config.get_main_option("sqlalchemy.url")
    assert configured_alembic_url == isolated_test_database_url
    assert pg_engine.url.render_as_string(hide_password=False) == isolated_test_database_url
    assert os.environ.get("DATABASE_URL") != isolated_test_database_url


# ============================================================
# Pruebas de persistencia, consultas y restricciones PostgreSQL
# ============================================================


def test_persist_and_retrieve_user_by_id_email_and_role(
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Persiste User en PostgreSQL y lo recupera por UUID, correo normalizado y rol."""
    user = _make_user(
        email="  Pg.User@Example.COM ",
        role=Role.CUSTOMER,
        is_active=True,
        full_name="Cliente PostgreSQL",
    )

    with session_scope(pg_session_factory) as session:
        repo = SqlAlchemyUserRepository(session)
        repo.add(user)

    with session_scope(pg_session_factory) as session:
        repo = SqlAlchemyUserRepository(session)
        by_id = repo.get_by_id(user.id)
        by_email = repo.get_by_email("  PG.USER@example.com ")

        assert by_id is not None
        assert by_email is not None
        assert by_id == by_email
        assert by_id.email == "pg.user@example.com"
        assert by_id.password_hash == SYNTHETIC_HASH
        assert by_id.role is Role.CUSTOMER
        assert by_id.is_active is True
        assert by_id.full_name == "Cliente PostgreSQL"
        assert by_id.created_at.utcoffset() == timedelta(0)
        assert repo.exists_by_role(Role.CUSTOMER) is True
        assert repo.exists_by_role(Role.ADMIN) is False


def test_rejects_duplicate_email_and_duplicate_uuid_in_postgres(
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Rechaza correo duplicado y UUID duplicado diferenciando excepciones de dominio."""
    original = _make_user(email="unique.pg@example.com")
    with session_scope(pg_session_factory) as session:
        SqlAlchemyUserRepository(session).add(original)

    duplicate_email = _make_user(email="UNIQUE.PG@example.com")
    with pytest.raises(EmailAlreadyExistsError):
        with session_scope(pg_session_factory) as session:
            SqlAlchemyUserRepository(session).add(duplicate_email)

    duplicate_uuid = User(
        id=original.id,
        email="other.uuid@example.com",
        password_hash=SYNTHETIC_HASH,
        role=Role.CUSTOMER,
        created_at=datetime(2026, 12, 16, 13, 20, tzinfo=timezone.utc),
    )
    with pytest.raises(IdentityPersistenceError):
        with session_scope(pg_session_factory) as session:
            SqlAlchemyUserRepository(session).add(duplicate_uuid)


def test_postgres_check_constraint_rejects_invalid_role(
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Verifica que ck_users_role rechaza en PostgreSQL perfiles distintos de ADMIN/CUSTOMER."""
    invalid_model = UserModel(
        id=uuid4(),
        email="invalid.role@example.com",
        hashed_password=SYNTHETIC_HASH,
        role="SUPERADMIN",
        is_active=True,
        created_at=datetime(2026, 12, 16, 13, 20, tzinfo=timezone.utc),
        updated_at=datetime(2026, 12, 16, 13, 20, tzinfo=timezone.utc),
    )

    with pytest.raises(IntegrityError):
        with session_scope(pg_session_factory) as session:
            session.add(invalid_model)
            session.flush()


def test_postgres_partial_unique_index_enforces_single_admin(
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Garantiza como máximo un ADMIN mediante uq_users_single_admin permitiendo varios CUSTOMER."""
    admin_one = _make_user(email="admin.one@example.com", role=Role.ADMIN)
    customer_one = _make_user(email="customer.one@example.com", role=Role.CUSTOMER)
    customer_two = _make_user(email="customer.two@example.com", role=Role.CUSTOMER)

    with session_scope(pg_session_factory) as session:
        repo = SqlAlchemyUserRepository(session)
        repo.add(admin_one)
        repo.add(customer_one)
        repo.add(customer_two)

    admin_two = _make_user(email="admin.two@example.com", role=Role.ADMIN)
    with pytest.raises(AdminBootstrapConflictError):
        with session_scope(pg_session_factory) as session:
            SqlAlchemyUserRepository(session).add(admin_two)


# ============================================================
# Pruebas transaccionales: savepoints, no autocommit y rollback
# ============================================================


def test_savepoint_recovers_after_integrity_error_preserving_outer_transaction(
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Permite continuar y confirmar la transacción externa tras un IntegrityError recuperado."""
    user_a = _make_user(email="tx.alpha@example.com")
    duplicate_a = _make_user(email="TX.ALPHA@example.com")
    user_c = _make_user(email="tx.charlie@example.com")

    with session_scope(pg_session_factory) as session:
        repo = SqlAlchemyUserRepository(session)
        repo.add(user_a)

        with pytest.raises(EmailAlreadyExistsError):
            repo.add(duplicate_a)

        repo.add(user_c)

    with session_scope(pg_session_factory) as session:
        repo = SqlAlchemyUserRepository(session)
        assert repo.get_by_id(user_a.id) is not None
        assert repo.get_by_id(user_c.id) is not None


def test_repository_does_not_commit_independently_and_supports_rollback(
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Comprueba ausencia de commit en repositorio y reversión efectiva ante rollback."""
    pending_user = _make_user(email="pending.tx@example.com")

    session_writer = pg_session_factory()
    session_reader = pg_session_factory()
    try:
        repo_writer = SqlAlchemyUserRepository(session_writer)
        repo_reader = SqlAlchemyUserRepository(session_reader)

        repo_writer.add(pending_user)
        assert repo_reader.get_by_id(pending_user.id) is None

        session_writer.rollback()
        assert repo_reader.get_by_id(pending_user.id) is None
    finally:
        session_writer.close()
        session_reader.close()


# ============================================================
# Pruebas de concurrencia real en PostgreSQL 17
# ============================================================


def test_concurrent_inserts_same_email_in_postgres(
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Dos inserciones concurrentes con igual correo permiten una sola fila y lanzan conflicto."""
    barrier = Barrier(2)

    def _insert_same_email(suffix: int) -> str:
        user = _make_user(email="concurrent.mail@example.com", full_name=f"Worker {suffix}")
        barrier.wait(timeout=10)
        try:
            with session_scope(pg_session_factory) as session:
                SqlAlchemyUserRepository(session).add(user)
            return "created"
        except EmailAlreadyExistsError:
            return "duplicate"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = sorted(pool.map(_insert_same_email, (1, 2)))

    assert outcomes == ["created", "duplicate"]
    with session_scope(pg_session_factory) as session:
        rows = session.scalars(
            select(UserModel).where(UserModel.email == "concurrent.mail@example.com")
        ).all()
        assert len(rows) == 1


def test_concurrent_admin_inserts_different_emails_in_postgres(
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Dos inserciones concurrentes de ADMIN con correos distintos dejan como máximo un ADMIN."""
    barrier = Barrier(2)

    def _insert_admin(index: int) -> str:
        admin = _make_user(email=f"concurrent.admin.{index}@example.com", role=Role.ADMIN)
        barrier.wait(timeout=10)
        try:
            with session_scope(pg_session_factory) as session:
                SqlAlchemyUserRepository(session).add(admin)
            return "created"
        except AdminBootstrapConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = sorted(pool.map(_insert_admin, (1, 2)))

    assert outcomes == ["conflict", "created"]
    with session_scope(pg_session_factory) as session:
        admins = session.scalars(select(UserModel).where(UserModel.role == "ADMIN")).all()
        assert len(admins) == 1
