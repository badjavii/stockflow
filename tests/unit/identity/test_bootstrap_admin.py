# ============================================================
"""
@file tests/unit/identity/test_bootstrap_admin.py
@author Javier Otero
@brief Pruebas unitarias de BootstrapAdmin y bootstrap_cli (T-ID-03).

@see specs/identity/spec.md
@see specs/identity/tasks.md
"""
# ============================================================

from datetime import datetime, timezone
import io
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.identity.adapters.inbound.bootstrap_cli import run_bootstrap
from app.identity.application.bootstrap_admin import BootstrapAdmin, BootstrapAdminResult
from app.identity.domain.exceptions import (
    AdminBootstrapConfigError,
    AdminBootstrapConflictError,
    EmailAlreadyExistsError,
    IdentityPersistenceError,
    InactiveUserError,
)
from app.identity.domain.models import Role, User
from app.infrastructure.config import Settings
from tests.unit.identity.fakes import FakePasswordHasher, FakeUserRepository


# ============================================================
# Constantes sintéticas para pruebas unitarias de bootstrap
# ============================================================

## @brief Correo administrativo sintético para pruebas unitarias.
ADMIN_EMAIL = "admin@example.com"

## @brief Contraseña administrativa sintética válida (>= 15 caracteres).
ADMIN_PASSWORD = "AdminSyntheticPass!123"

## @brief Segunda contraseña administrativa sintética para validar preservación.
NEW_ADMIN_PASSWORD = "AnotherValidAdminPass!456"


def _make_settings(*, admin_email: str | None, admin_password: str | None) -> Settings:
    return Settings(
        _env_file=None,
        DATABASE_URL="postgresql+psycopg://testuser:DbSecretPass123!@localhost:5432/testdb",
        JWT_SECRET_KEY="synthetic-test-jwt-secret-32byte",
        ADMIN_EMAIL=admin_email,
        ADMIN_PASSWORD=admin_password,
    )


# ============================================================
# Pruebas unitarias del caso de uso BootstrapAdmin
# ============================================================


def test_bootstrap_admin_creates_initial_admin_when_absent() -> None:
    """Crea el administrador inicial desde entorno cuando no existe ningún ADMIN."""
    repo = FakeUserRepository()
    hasher = FakePasswordHasher()
    use_case = BootstrapAdmin(user_repository=repo, password_hasher=hasher)

    result = use_case.execute(f"  {ADMIN_EMAIL.upper()} ", ADMIN_PASSWORD)

    assert isinstance(result, BootstrapAdminResult)
    assert result.created is True
    assert result.user.email == ADMIN_EMAIL
    assert result.user.role is Role.ADMIN
    assert result.user.is_active is True
    assert hasher.verify(ADMIN_PASSWORD, result.user.password_hash) is True


def test_bootstrap_admin_is_idempotent_and_preserves_uuid_and_password_hash() -> None:
    """Mantiene UUID y hash existentes aunque cambie ADMIN_PASSWORD en entorno."""
    repo = FakeUserRepository()
    hasher = FakePasswordHasher()
    use_case = BootstrapAdmin(user_repository=repo, password_hasher=hasher)

    first = use_case.execute(ADMIN_EMAIL, ADMIN_PASSWORD)
    second = use_case.execute(ADMIN_EMAIL, NEW_ADMIN_PASSWORD)

    assert second.created is False
    assert second.user.id == first.user.id
    assert second.user.password_hash == first.user.password_hash
    assert hasher.verify(ADMIN_PASSWORD, second.user.password_hash) is True
    assert hasher.verify(NEW_ADMIN_PASSWORD, second.user.password_hash) is False


def test_bootstrap_admin_rejects_customer_collision_without_privilege_escalation() -> None:
    """Falla de forma controlada si ADMIN_EMAIL pertenece a un CUSTOMER existente."""
    customer = User(
        id=uuid4(),
        email=ADMIN_EMAIL,
        password_hash="fake-argon2:CustomerPass!12345",
        role=Role.CUSTOMER,
        created_at=datetime(2026, 12, 16, 18, 0, tzinfo=timezone.utc),
    )
    repo = FakeUserRepository(initial_users=[customer])
    use_case = BootstrapAdmin(user_repository=repo, password_hasher=FakePasswordHasher())

    with pytest.raises(AdminBootstrapConflictError):
        use_case.execute(ADMIN_EMAIL, ADMIN_PASSWORD)

    stored = repo.get_by_id(customer.id)
    assert stored is not None
    assert stored.role is Role.CUSTOMER


def test_bootstrap_admin_rejects_different_email_when_another_admin_exists() -> None:
    """Impide crear un segundo ADMIN cuando cambia ADMIN_EMAIL."""
    repo = FakeUserRepository()
    use_case = BootstrapAdmin(user_repository=repo, password_hasher=FakePasswordHasher())
    use_case.execute(ADMIN_EMAIL, ADMIN_PASSWORD)

    with pytest.raises(AdminBootstrapConflictError):
        use_case.execute("second.admin@example.com", NEW_ADMIN_PASSWORD)


def test_bootstrap_admin_informs_inactive_admin_without_reactivating_or_modifying() -> None:
    """Informa de forma controlada un ADMIN inactivo sin reactivarlo ni alterarlo."""
    inactive_admin = User(
        id=uuid4(),
        email=ADMIN_EMAIL,
        password_hash="fake-argon2:OriginalAdminPass!1",
        role=Role.ADMIN,
        created_at=datetime(2026, 12, 16, 18, 0, tzinfo=timezone.utc),
        is_active=False,
    )
    repo = FakeUserRepository(initial_users=[inactive_admin])
    use_case = BootstrapAdmin(user_repository=repo, password_hasher=FakePasswordHasher())

    with pytest.raises(InactiveUserError):
        use_case.execute(ADMIN_EMAIL, NEW_ADMIN_PASSWORD)

    persisted = repo.get_by_id(inactive_admin.id)
    assert persisted is not None
    assert persisted.is_active is False
    assert persisted.password_hash == inactive_admin.password_hash


@pytest.mark.parametrize(
    ("bad_email", "bad_password"),
    [
        (None, ADMIN_PASSWORD),
        (ADMIN_EMAIL, None),
        ("", ADMIN_PASSWORD),
        ("not-an-email", ADMIN_PASSWORD),
        (ADMIN_EMAIL, "short-14-chars"),
        (ADMIN_EMAIL, "x" * 129),
        (ADMIN_EMAIL, " " * 15),
    ],
)
def test_bootstrap_admin_rejects_invalid_or_incomplete_config_without_leaking_secret(
    bad_email: str | None,
    bad_password: str | None,
) -> None:
    """Rechaza configuración faltante o fuera de política sin exponer contraseñas."""
    use_case = BootstrapAdmin(
        user_repository=FakeUserRepository(),
        password_hasher=FakePasswordHasher(),
    )

    with pytest.raises(AdminBootstrapConfigError) as exc_info:
        use_case.execute(bad_email, bad_password)

    if bad_password and bad_password.strip():
        assert bad_password not in str(exc_info.value)


def test_bootstrap_admin_recovers_from_concurrent_same_admin_insert() -> None:
    """Si otro proceso inserta concurrentemente el mismo ADMIN, resuelve idempotente."""
    repo = FakeUserRepository()
    hasher = FakePasswordHasher()
    concurrent_admin = User(
        id=uuid4(),
        email=ADMIN_EMAIL,
        password_hash=hasher.hash(ADMIN_PASSWORD),
        role=Role.ADMIN,
        created_at=datetime(2026, 12, 16, 18, 0, tzinfo=timezone.utc),
    )

    class _RaceRepo(FakeUserRepository):
        def __init__(self) -> None:
            super().__init__()
            self._race_triggered = False

        def add(self, user: User) -> User:
            if not self._race_triggered:
                self._race_triggered = True
                super().add(concurrent_admin)
                raise EmailAlreadyExistsError("Colisión simulada")
            return super().add(user)

    race_repo = _RaceRepo()
    result = BootstrapAdmin(race_repo, hasher).execute(ADMIN_EMAIL, NEW_ADMIN_PASSWORD)
    assert result.created is False
    assert result.user.id == concurrent_admin.id


def test_bootstrap_admin_recovers_when_same_admin_created_between_get_and_exists_by_role() -> None:
    """Resuelve idempotentemente si otro proceso crea el ADMIN entre get_by_email y exists_by_role."""
    hasher = FakePasswordHasher()
    concurrent_admin = User(
        id=uuid4(),
        email=ADMIN_EMAIL,
        password_hash=hasher.hash(ADMIN_PASSWORD),
        role=Role.ADMIN,
        created_at=datetime(2026, 12, 16, 18, 0, tzinfo=timezone.utc),
    )

    class _BetweenChecksRaceRepo(FakeUserRepository):
        def __init__(self) -> None:
            super().__init__()
            self._race_triggered = False

        def exists_by_role(self, role: Role) -> bool:
            if role is Role.ADMIN and not self._race_triggered:
                self._race_triggered = True
                super().add(concurrent_admin)
            return super().exists_by_role(role)

    race_repo = _BetweenChecksRaceRepo()
    result = BootstrapAdmin(race_repo, hasher).execute(ADMIN_EMAIL, NEW_ADMIN_PASSWORD)
    assert result.created is False
    assert result.user.id == concurrent_admin.id
    assert result.user.password_hash == concurrent_admin.password_hash


def test_bootstrap_admin_rejects_inactive_admin_created_between_get_and_exists_by_role() -> None:
    """Rechaza sin modificar si aparece un ADMIN inactivo entre get_by_email y exists_by_role."""
    hasher = FakePasswordHasher()
    inactive_admin = User(
        id=uuid4(),
        email=ADMIN_EMAIL,
        password_hash=hasher.hash(ADMIN_PASSWORD),
        role=Role.ADMIN,
        created_at=datetime(2026, 12, 16, 18, 0, tzinfo=timezone.utc),
        is_active=False,
    )

    class _InactiveRaceRepo(FakeUserRepository):
        def __init__(self) -> None:
            super().__init__()
            self._race_triggered = False

        def exists_by_role(self, role: Role) -> bool:
            if role is Role.ADMIN and not self._race_triggered:
                self._race_triggered = True
                super().add(inactive_admin)
            return super().exists_by_role(role)

    race_repo = _InactiveRaceRepo()
    with pytest.raises(InactiveUserError):
        BootstrapAdmin(race_repo, hasher).execute(ADMIN_EMAIL, NEW_ADMIN_PASSWORD)

    persisted = race_repo.get_by_id(inactive_admin.id)
    assert persisted is not None
    assert persisted.is_active is False
    assert persisted.password_hash == inactive_admin.password_hash


def test_bootstrap_admin_does_not_mask_unexpected_persistence_errors() -> None:
    """No interpreta errores generales de integridad como inicializaciones exitosas."""
    repo = FakeUserRepository()

    class _BrokenRepo(FakeUserRepository):
        def add(self, user: User) -> User:
            raise IdentityPersistenceError("Fallo general de integridad")

    with pytest.raises(IdentityPersistenceError):
        BootstrapAdmin(_BrokenRepo(), FakePasswordHasher()).execute(ADMIN_EMAIL, ADMIN_PASSWORD)
    assert repo.exists_by_role(Role.ADMIN) is False


# ============================================================
# Pruebas unitarias de manejo de salida y rollback en bootstrap_cli
# ============================================================


def test_bootstrap_cli_returns_nonzero_and_rolls_back_without_leaking_secrets() -> None:
    """Ante fallo de configuración o conflicto, revierte y oculta secretos en stderr."""
    fake_session = MagicMock()
    out = io.StringIO()
    err = io.StringIO()
    bad_settings = _make_settings(admin_email=ADMIN_EMAIL, admin_password="too-short-pass")

    exit_code = run_bootstrap(
        bad_settings,
        session_factory=lambda: fake_session,
        out=out,
        err=err,
    )

    assert exit_code != 0
    fake_session.commit.assert_not_called()
    fake_session.rollback.assert_called_once()
    fake_session.close.assert_called_once()
    combined_output = out.getvalue() + err.getvalue()
    assert "too-short-pass" not in combined_output
    assert "DbSecretPass123!" not in combined_output
    assert "synthetic-test-jwt-secret-32byte" not in combined_output
