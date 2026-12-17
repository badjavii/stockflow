# ============================================================
"""
@file tests/integration/identity/test_bootstrap_admin_integration.py
@author Javier Otero
@brief Pruebas de integración en PostgreSQL 17 para bootstrap_admin y bootstrap_cli (T-ID-03).

@see specs/identity/spec.md
@see specs/identity/tasks.md
"""
# ============================================================

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import io
import os
from pathlib import Path
import subprocess
import sys
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.identity.adapters.inbound.bootstrap_cli import run_bootstrap
from app.identity.adapters.outbound.argon2_hasher import Argon2PasswordHasher
from app.identity.adapters.outbound.persistence.models import UserModel
from app.identity.adapters.outbound.persistence.user_repository import SqlAlchemyUserRepository
from app.identity.application.bootstrap_admin import BootstrapAdmin
from app.identity.application.register_customer import RegisterCustomer
from app.identity.domain.exceptions import (
    AdminBootstrapConflictError,
    EmailAlreadyExistsError,
    InactiveUserError,
)
from app.identity.domain.models import Role, User
from app.infrastructure.config import Settings
from app.infrastructure.database import session_scope


# ============================================================
# Constantes sintéticas para pruebas de integración
# ============================================================

## @brief Correo administrativo sintético para pruebas en PostgreSQL 17.
ADMIN_EMAIL = "admin.integration@example.com"

## @brief Contraseña administrativa sintética válida para pruebas en PostgreSQL 17.
ADMIN_PASSWORD = "IntegrationAdminPass!123"

## @brief Segunda contraseña administrativa sintética para validar idempotencia.
ALT_ADMIN_PASSWORD = "SecondIntegrationAdmin!456"

## @brief Clave JWT sintética de 32 bytes para construir Settings de prueba.
SYNTHETIC_JWT_KEY = "synthetic-integration-jwt-key-32"


def _build_test_settings(
    db_url: str,
    *,
    admin_email: str | None = ADMIN_EMAIL,
    admin_password: str | None = ADMIN_PASSWORD,
) -> Settings:
    return Settings(
        _env_file=None,
        DATABASE_URL=db_url,
        JWT_SECRET_KEY=SYNTHETIC_JWT_KEY,
        ADMIN_EMAIL=admin_email,
        ADMIN_PASSWORD=admin_password,
    )


# ============================================================
# Pruebas de integración: RegisterCustomer y BootstrapAdmin
# ============================================================


def test_register_customer_persists_argon2_hash_and_rejects_duplicate_in_postgres(
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Persiste CUSTOMER con hash Argon2id real y rechaza duplicados en PostgreSQL."""
    hasher = Argon2PasswordHasher()
    raw_password = "  CustomerIntegration!15 "

    with session_scope(pg_session_factory) as session:
        repo = SqlAlchemyUserRepository(session)
        created = RegisterCustomer(repo, hasher).execute("  Cust.One@Example.COM ", raw_password)

    with session_scope(pg_session_factory) as session:
        row = session.scalar(select(UserModel).where(UserModel.id == created.id))
        assert row is not None
        assert row.email == "cust.one@example.com"
        assert row.role == "CUSTOMER"
        assert row.hashed_password != raw_password
        assert row.hashed_password.startswith("$argon2id$")
        assert hasher.verify(raw_password, row.hashed_password) is True

    with pytest.raises(EmailAlreadyExistsError):
        with session_scope(pg_session_factory) as session:
            RegisterCustomer(SqlAlchemyUserRepository(session), hasher).execute(
                "cust.one@example.com",
                raw_password,
            )


def test_concurrent_register_customer_same_email_persists_only_one_user_in_postgres(
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Registros concurrentes con igual correo persisten exactamente un CUSTOMER."""
    barrier = Barrier(2)
    hasher = Argon2PasswordHasher()

    def _register_once(email: str) -> str:
        barrier.wait(timeout=10)
        try:
            with session_scope(pg_session_factory) as session:
                RegisterCustomer(SqlAlchemyUserRepository(session), hasher).execute(
                    email,
                    "ConcurrentCustomer!15",
                )
            return "created"
        except EmailAlreadyExistsError:
            return "duplicate"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = sorted(
            pool.map(
                _register_once,
                ("  Race.Customer@Example.COM ", "race.customer@example.com"),
            )
        )

    assert outcomes == ["created", "duplicate"]
    with session_scope(pg_session_factory) as session:
        rows = session.scalars(
            select(UserModel).where(UserModel.email == "race.customer@example.com")
        ).all()
        assert len(rows) == 1
        assert rows[0].role == "CUSTOMER"


def test_bootstrap_cli_commits_idempotently_and_preserves_credentials(
    pg_session_factory: sessionmaker[Session],
    isolated_test_database_url: str,
) -> None:
    """Ejecuta run_bootstrap confirmando en PostgreSQL y manteniendo idempotencia."""
    out_first = io.StringIO()
    err_first = io.StringIO()
    settings_first = _build_test_settings(isolated_test_database_url)

    code_first = run_bootstrap(
        settings_first,
        session_factory=pg_session_factory,
        out=out_first,
        err=err_first,
    )
    assert code_first == 0
    assert ADMIN_PASSWORD not in out_first.getvalue() + err_first.getvalue()

    with session_scope(pg_session_factory) as session:
        first_row = session.scalar(select(UserModel).where(UserModel.email == ADMIN_EMAIL))
        assert first_row is not None
        assert first_row.role == "ADMIN"
        first_id = first_row.id
        first_hash = first_row.hashed_password
        assert Argon2PasswordHasher().verify(ADMIN_PASSWORD, first_hash) is True

    out_second = io.StringIO()
    err_second = io.StringIO()
    settings_second = _build_test_settings(
        isolated_test_database_url,
        admin_password=ALT_ADMIN_PASSWORD,
    )
    code_second = run_bootstrap(
        settings_second,
        session_factory=pg_session_factory,
        out=out_second,
        err=err_second,
    )
    assert code_second == 0

    with session_scope(pg_session_factory) as session:
        admins = session.scalars(select(UserModel).where(UserModel.role == "ADMIN")).all()
        assert len(admins) == 1
        assert admins[0].id == first_id
        assert admins[0].hashed_password == first_hash


def test_bootstrap_cli_rejects_customer_collision_different_admin_and_inactive_admin(
    pg_session_factory: sessionmaker[Session],
    isolated_test_database_url: str,
) -> None:
    """Verifica rollback y rechazo ante CUSTOMER previo, cambio de correo e ADMIN inactivo."""
    hasher = Argon2PasswordHasher()
    with session_scope(pg_session_factory) as session:
        RegisterCustomer(SqlAlchemyUserRepository(session), hasher).execute(
            "existing.customer@example.com",
            "CustomerPass!12345",
        )

    err_customer = io.StringIO()
    code_customer = run_bootstrap(
        _build_test_settings(
            isolated_test_database_url,
            admin_email="existing.customer@example.com",
        ),
        session_factory=pg_session_factory,
        out=io.StringIO(),
        err=err_customer,
    )
    assert code_customer != 0

    with session_scope(pg_session_factory) as session:
        cust = session.scalar(
            select(UserModel).where(UserModel.email == "existing.customer@example.com")
        )
        assert cust is not None
        assert cust.role == "CUSTOMER"

    assert run_bootstrap(
        _build_test_settings(isolated_test_database_url),
        session_factory=pg_session_factory,
        out=io.StringIO(),
        err=io.StringIO(),
    ) == 0

    code_other_email = run_bootstrap(
        _build_test_settings(
            isolated_test_database_url,
            admin_email="other.admin@example.com",
        ),
        session_factory=pg_session_factory,
        out=io.StringIO(),
        err=io.StringIO(),
    )
    assert code_other_email != 0

    with session_scope(pg_session_factory) as session:
        admin_row = session.scalar(select(UserModel).where(UserModel.email == ADMIN_EMAIL))
        assert admin_row is not None
        admin_row.is_active = False

    with pytest.raises(InactiveUserError):
        with session_scope(pg_session_factory) as session:
            BootstrapAdmin(SqlAlchemyUserRepository(session), hasher).execute(
                ADMIN_EMAIL,
                ALT_ADMIN_PASSWORD,
            )

    with session_scope(pg_session_factory) as session:
        admin_after = session.scalar(select(UserModel).where(UserModel.email == ADMIN_EMAIL))
        assert admin_after is not None
        assert admin_after.is_active is False


def test_concurrent_bootstrap_same_email_in_postgres(
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Ejecuciones concurrentes de BootstrapAdmin con igual correo terminan sin error."""
    barrier = Barrier(2)
    hasher = Argon2PasswordHasher()

    def _run_once(password: str) -> bool:
        barrier.wait(timeout=10)
        with session_scope(pg_session_factory) as session:
            result = BootstrapAdmin(SqlAlchemyUserRepository(session), hasher).execute(
                ADMIN_EMAIL,
                password,
            )
            return result.created

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = sorted(pool.map(_run_once, (ADMIN_PASSWORD, ALT_ADMIN_PASSWORD)))

    assert outcomes == [False, True]
    with session_scope(pg_session_factory) as session:
        admins = session.scalars(select(UserModel).where(UserModel.role == "ADMIN")).all()
        assert len(admins) == 1


def test_concurrent_bootstrap_different_emails_in_postgres(
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Ejecuciones concurrentes con correos distintos dejan exactamente un ADMIN."""
    barrier = Barrier(2)
    hasher = Argon2PasswordHasher()

    def _run_once(email: str) -> str:
        barrier.wait(timeout=10)
        try:
            with session_scope(pg_session_factory) as session:
                BootstrapAdmin(SqlAlchemyUserRepository(session), hasher).execute(
                    email,
                    ADMIN_PASSWORD,
                )
            return "ok"
        except AdminBootstrapConflictError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = sorted(
            pool.map(_run_once, ("concurrent.admin.1@example.com", "concurrent.admin.2@example.com"))
        )

    assert outcomes == ["conflict", "ok"]
    with session_scope(pg_session_factory) as session:
        admins = session.scalars(select(UserModel).where(UserModel.role == "ADMIN")).all()
        assert len(admins) == 1


def test_bootstrap_cli_subprocess_entrypoint_commits_against_isolated_postgres(
    pg_session_factory: sessionmaker[Session],
    isolated_test_database_url: str,
) -> None:
    """Ejecuta python -m app.identity.adapters.inbound.bootstrap_cli en subproceso real."""
    project_root = Path(__file__).resolve().parents[3]
    env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": str(project_root),
        "DATABASE_URL": isolated_test_database_url,
        "JWT_SECRET_KEY": SYNTHETIC_JWT_KEY,
        "ADMIN_EMAIL": ADMIN_EMAIL,
        "ADMIN_PASSWORD": ADMIN_PASSWORD,
    }
    proc = subprocess.run(
        [sys.executable, "-m", "app.identity.adapters.inbound.bootstrap_cli"],
        cwd=project_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 0, proc.stderr
    assert ADMIN_PASSWORD not in proc.stdout + proc.stderr
    assert "test_pass_only" not in proc.stdout + proc.stderr

    with session_scope(pg_session_factory) as session:
        admin_row = session.scalar(select(UserModel).where(UserModel.email == ADMIN_EMAIL))
        assert admin_row is not None
        assert admin_row.role == "ADMIN"
