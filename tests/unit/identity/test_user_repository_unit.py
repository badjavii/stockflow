# ============================================================
"""
@file tests/unit/identity/test_user_repository_unit.py
@author Javier Otero
@brief Pruebas unitarias de contratos transaccionales del repositorio y session_scope (T-ID-02).

@see specs/identity/plan.md
@see specs/identity/tasks.md
"""
# ============================================================

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError

from app.identity.adapters.outbound.persistence.user_repository import SqlAlchemyUserRepository
from app.identity.application.ports.user_repository import UserRepository
from app.identity.domain.exceptions import (
    AdminBootstrapConflictError,
    EmailAlreadyExistsError,
    IdentityPersistenceError,
)
from app.identity.domain.models import Role, User
from app.infrastructure.database import session_scope


# ============================================================
# Constantes sintéticas para pruebas de repositorio sin BD
# ============================================================

## @brief Hash sintético utilizado en pruebas unitarias de repositorio.
SYNTHETIC_HASH = "$synthetic-argon2$v=19$repo-unit"


def _make_user(*, role: Role = Role.CUSTOMER) -> User:
    return User(
        id=uuid4(),
        email="repo.unit@example.com",
        password_hash=SYNTHETIC_HASH,
        role=role,
        created_at=datetime(2026, 12, 16, 13, 0, tzinfo=timezone.utc),
    )


def _pg_integrity_error(
    *,
    constraint_name: str | None,
    pgcode: str | None = "23505",
    raw_detail: str = "Key (email)=(sensitive@example.com) already exists.",
) -> IntegrityError:
    diag = SimpleNamespace(constraint_name=constraint_name)
    orig = SimpleNamespace(diag=diag, pgcode=pgcode, sqlstate=pgcode)
    orig_cls = type("SyntheticPgError", (Exception,), {})
    orig_exc = orig_cls(raw_detail)
    orig_exc.diag = diag
    orig_exc.pgcode = pgcode
    orig_exc.sqlstate = pgcode
    return IntegrityError("INSERT INTO users ...", {"hashed_password": SYNTHETIC_HASH}, orig_exc)


# ============================================================
# Pruebas de ausencia de commits y clasificación estricta de errores
# ============================================================


def test_repository_implements_port_and_never_calls_commit() -> None:
    """Verifica cumplimiento del protocolo UserRepository sin commits independientes."""
    session = MagicMock()
    savepoint = MagicMock()
    session.begin_nested.return_value.__enter__.return_value = savepoint

    repo = SqlAlchemyUserRepository(session)
    assert isinstance(repo, UserRepository)

    user = _make_user()
    persisted = repo.add(user)

    assert persisted.id == user.id
    session.begin_nested.assert_called_once()
    session.add.assert_called_once()
    session.flush.assert_called_once()
    session.commit.assert_not_called()


def test_repository_differentiates_postgres_integrity_errors_without_leaking_context() -> None:
    """Clasifica por SQLSTATE y constraint_name sin depender de texto ni encadenar secretos."""
    cases = [
        ("users_email_key", "23505", EmailAlreadyExistsError),
        ("uq_users_email", "23505", EmailAlreadyExistsError),
        ("uq_users_single_admin", "23505", AdminBootstrapConflictError),
        ("users_pkey", "23505", IdentityPersistenceError),
        ("ck_users_role", "23514", IdentityPersistenceError),
        (None, "23505", IdentityPersistenceError),
        ("users_email_key", "23502", IdentityPersistenceError),
    ]
    for constraint, pgcode, expected_exc in cases:
        session = MagicMock()
        session.begin_nested.return_value.__enter__.return_value = MagicMock()
        session.flush.side_effect = _pg_integrity_error(
            constraint_name=constraint,
            pgcode=pgcode,
            raw_detail="Detail containing email uq_users_single_admin and sensitive@example.com",
        )
        repo = SqlAlchemyUserRepository(session)

        with pytest.raises(expected_exc) as exc_info:
            repo.add(_make_user())

        assert exc_info.value.__cause__ is None
        assert "sensitive@example.com" not in str(exc_info.value)
        assert SYNTHETIC_HASH not in str(exc_info.value)
        session.commit.assert_not_called()


def test_repository_does_not_swallow_unexpected_non_integrity_errors() -> None:
    """Propaga errores inesperados sin ocultarlos ni confundirlos con conflictos de unicidad."""
    session = MagicMock()
    session.begin_nested.return_value.__enter__.return_value = MagicMock()
    session.flush.side_effect = OperationalError("SELECT 1", {}, Exception("db down"))
    repo = SqlAlchemyUserRepository(session)

    with pytest.raises(OperationalError):
        repo.add(_make_user())


def test_session_scope_commits_on_success_and_rollbacks_on_error() -> None:
    """Verifica commit en éxito y rollback ante fallo desde el límite transaccional."""
    ok_session = MagicMock()
    with session_scope(lambda: ok_session) as session:
        assert session is ok_session
    ok_session.commit.assert_called_once()
    ok_session.rollback.assert_not_called()
    ok_session.close.assert_called_once()

    err_session = MagicMock()
    with pytest.raises(RuntimeError):
        with session_scope(lambda: err_session):
            raise RuntimeError("fallo simulado")
    err_session.commit.assert_not_called()
    err_session.rollback.assert_called_once()
    err_session.close.assert_called_once()
