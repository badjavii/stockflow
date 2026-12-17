# ============================================================
"""
@file tests/unit/identity/test_register_customer.py
@author Javier Otero
@brief Pruebas unitarias del caso de uso RegisterCustomer (T-ID-03).

@see specs/identity/spec.md
@see specs/identity/tasks.md
"""
# ============================================================

from datetime import timedelta
import inspect
from uuid import UUID

import pytest

from app.identity.application.register_customer import RegisterCustomer
from app.identity.domain.exceptions import (
    EmailAlreadyExistsError,
    InvalidEmailError,
    InvalidPasswordError,
)
from app.identity.domain.models import Role
from tests.unit.identity.fakes import FakePasswordHasher, FakeUserRepository


# ============================================================
# Constantes sintéticas para pruebas unitarias de registro
# ============================================================

## @brief Contraseña sintética válida de al menos 15 caracteres con espacios.
VALID_PASSWORD = "  CustomerPass!15 "


# ============================================================
# Pruebas de registro exclusivo CUSTOMER y validaciones
# ============================================================


def test_register_customer_signature_excludes_role_parameter() -> None:
    """Garantiza que RegisterCustomer.execute no admita un perfil de autorización."""
    params = set(inspect.signature(RegisterCustomer.execute).parameters)
    assert params == {"self", "email", "plain_password"}


def test_register_customer_creates_active_customer_with_normalized_email_and_hash() -> None:
    """Registra CUSTOMER con UUID, correo normalizado, UTC, is_active y password_hash."""
    repo = FakeUserRepository()
    hasher = FakePasswordHasher()
    use_case = RegisterCustomer(user_repository=repo, password_hasher=hasher)

    created = use_case.execute("  New.Customer@Example.COM ", VALID_PASSWORD)

    assert isinstance(created.id, UUID)
    assert created.email == "new.customer@example.com"
    assert created.role is Role.CUSTOMER
    assert created.is_active is True
    assert created.created_at.utcoffset() == timedelta(0)
    assert created.updated_at == created.created_at
    assert created.password_hash != VALID_PASSWORD
    assert hasher.verify(VALID_PASSWORD, created.password_hash) is True
    assert repo.get_by_id(created.id) == created


def test_register_customer_rejects_duplicate_email_case_insensitively() -> None:
    """Rechaza el registro cuando ya existe un usuario con el mismo correo normalizado."""
    repo = FakeUserRepository()
    hasher = FakePasswordHasher()
    use_case = RegisterCustomer(user_repository=repo, password_hasher=hasher)

    use_case.execute("duplicate@example.com", VALID_PASSWORD)

    with pytest.raises(EmailAlreadyExistsError):
        use_case.execute("  DUPLICATE@Example.COM ", VALID_PASSWORD)


@pytest.mark.parametrize(
    ("email", "password", "expected_exc"),
    [
        ("invalid-email", VALID_PASSWORD, InvalidEmailError),
        ("", VALID_PASSWORD, InvalidEmailError),
        ("valid@example.com", "short-14-chars", InvalidPasswordError),
        ("valid@example.com", "x" * 129, InvalidPasswordError),
        ("valid@example.com", " " * 16, InvalidPasswordError),
    ],
)
def test_register_customer_rejects_invalid_credentials_without_persisting(
    email: str,
    password: str,
    expected_exc: type[Exception],
) -> None:
    """Rechaza correos o contraseñas inválidas sin almacenar registros ni exponer contraseña."""
    repo = FakeUserRepository()
    hasher = FakePasswordHasher()
    use_case = RegisterCustomer(user_repository=repo, password_hasher=hasher)

    with pytest.raises(expected_exc) as exc_info:
        use_case.execute(email, password)

    if password.strip():
        assert password not in str(exc_info.value)
    assert repo.exists_by_role(Role.CUSTOMER) is False
