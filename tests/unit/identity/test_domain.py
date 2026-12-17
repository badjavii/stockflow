# ============================================================
"""
@file tests/unit/identity/test_domain.py
@author Javier Otero
@brief Pruebas unitarias de dominio, contratos y dobles de Identity (T-ID-01).

@details Verifica invariantes de User, Role, validación de correo y contraseña,
         inmutabilidad de AuthenticatedUser y TokenPayload, coherencia de los
         dobles en memoria con los protocolos y aislamiento del núcleo.

@see specs/identity/spec.md
@see specs/identity/tasks.md
"""
# ============================================================

import ast
from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

import pytest

from app.identity.application.ports.password_hasher import PasswordHasher
from app.identity.application.ports.token_service import TokenPayload, TokenService
from app.identity.application.ports.user_repository import UserRepository
from app.identity.domain.exceptions import (
    AdminBootstrapConflictError,
    EmailAlreadyExistsError,
    IdentityPersistenceError,
    InvalidEmailError,
    InvalidPasswordError,
    InvalidTokenError,
)
from app.identity.domain.models import (
    AuthenticatedUser,
    Role,
    User,
    validate_email,
    validate_password,
)
from tests.unit.identity.fakes import (
    FakePasswordHasher,
    FakeTokenService,
    FakeUserRepository,
)


# ============================================================
# Constantes sintéticas para pruebas unitarias
# ============================================================

## @brief Hash sintético utilizado únicamente en pruebas unitarias sin Argon2.
SYNTHETIC_HASH = "$synthetic-argon2$v=19$hash-value-for-tests"

## @brief Lista de dependencias externas prohibidas dentro del núcleo.
FORBIDDEN_CORE_IMPORTS = ("fastapi", "sqlalchemy", "jwt", "pwdlib", "pydantic", "pydantic_settings")


# ============================================================
# Pruebas de entidad User, Role e invariantes de correo
# ============================================================


def test_role_enum_contains_only_admin_and_customer() -> None:
    """Verifica que los perfiles válidos sean exclusivamente ADMIN y CUSTOMER."""
    assert list(Role) == [Role.ADMIN, Role.CUSTOMER]
    assert Role.ADMIN.value == "ADMIN"
    assert Role.CUSTOMER.value == "CUSTOMER"


def test_create_valid_user_normalizes_email_and_preserves_uuid() -> None:
    """Verifica construcción válida de User con UUID y normalización strip().lower()."""
    user_id = uuid4()
    created = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)

    user = User(
        id=user_id,
        email="  Alice.Tester@Example.COM ",
        password_hash=SYNTHETIC_HASH,
        role=Role.CUSTOMER,
        created_at=created,
    )

    assert isinstance(user.id, UUID)
    assert user.id == user_id
    assert user.email == "alice.tester@example.com"
    assert user.password_hash == SYNTHETIC_HASH
    assert user.role is Role.CUSTOMER
    assert user.created_at == created
    assert user.is_active is True
    assert user.full_name is None


def test_user_repr_does_not_expose_password_hash() -> None:
    """Comprueba que repr(user) nunca expone el valor de password_hash."""
    user = User(
        id=uuid4(),
        email="customer@example.com",
        password_hash=SYNTHETIC_HASH,
        role=Role.CUSTOMER,
        created_at=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
    )

    assert SYNTHETIC_HASH not in repr(user)
    assert SYNTHETIC_HASH not in str(user)


def test_user_rejects_invalid_role() -> None:
    """Rechaza la creación de User con un perfil distinto de ADMIN o CUSTOMER."""
    with pytest.raises((ValueError, TypeError)):
        User(
            id=uuid4(),
            email="customer@example.com",
            password_hash=SYNTHETIC_HASH,
            role="SUPERADMIN",  # type: ignore[arg-type]
            created_at=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
        )


def test_user_rejects_empty_password_hash() -> None:
    """Rechaza un User sin hash de contraseña almacenado."""
    with pytest.raises(ValueError):
        User(
            id=uuid4(),
            email="customer@example.com",
            password_hash="",
            role=Role.CUSTOMER,
            created_at=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
        )


@pytest.mark.parametrize(
    "raw_email",
    [
        "",
        "   ",
        "invalid-email",
        "user@",
        "@example.com",
        "user@domain",
        "user@@example.com",
        ".user@example.com",
        "user.@example.com",
        "user..name@example.com",
        "user@.example.com",
        "user@example.com.",
        "user@example..com",
        "user@-example.com",
        "user@example-.com",
        "user@example.c",
        "user name@example.com",
        "a" * 244 + "@example.com",  # 256 caracteres (> 255)
    ],
)
def test_validate_email_rejects_empty_invalid_or_overlong_emails(raw_email: str) -> None:
    """Rechaza correos vacíos, con formato inválido o mayores a 255 caracteres."""
    with pytest.raises(InvalidEmailError):
        validate_email(raw_email)


def test_user_accepts_utc_timestamps_and_rejects_naive_or_non_utc() -> None:
    """Garantiza que created_at y updated_at (si existe) sean conscientes de UTC."""
    utc_created = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
    utc_updated = datetime(2026, 12, 16, 12, 5, tzinfo=timezone.utc)

    valid_user = User(
        id=uuid4(),
        email="utc.user@example.com",
        password_hash=SYNTHETIC_HASH,
        role=Role.CUSTOMER,
        created_at=utc_created,
        updated_at=utc_updated,
    )
    assert valid_user.created_at == utc_created
    assert valid_user.updated_at == utc_updated

    naive_dt = datetime(2026, 12, 16, 12, 0)
    non_utc_dt = datetime(2026, 12, 16, 12, 0, tzinfo=timezone(timedelta(hours=-4)))

    for bad_dt in (naive_dt, non_utc_dt):
        with pytest.raises(ValueError):
            User(
                id=uuid4(),
                email="bad.created@example.com",
                password_hash=SYNTHETIC_HASH,
                role=Role.CUSTOMER,
                created_at=bad_dt,
            )
        with pytest.raises(ValueError):
            User(
                id=uuid4(),
                email="bad.updated@example.com",
                password_hash=SYNTHETIC_HASH,
                role=Role.CUSTOMER,
                created_at=utc_created,
                updated_at=bad_dt,
            )


def test_validate_email_accepts_255_characters_after_normalization() -> None:
    """Acepta exactamente 255 caracteres tras aplicar strip().lower()."""
    local_part = "a" * (255 - len("@example.com"))
    raw_email = f"  {local_part.upper()}@EXAMPLE.COM  "

    normalized = validate_email(raw_email)

    assert len(normalized) == 255
    assert normalized == f"{local_part}@example.com"


# ============================================================
# Pruebas de política independiente de contraseñas
# ============================================================


def test_validate_password_accepts_15_and_128_characters_preserving_content() -> None:
    """Acepta contraseñas límite (15 y 128) conservando espacios extremos/internos."""
    pwd_15 = "  ValidPass! 15"
    pwd_128 = "A" * 127 + "!"

    assert len(pwd_15) == 15
    assert len(pwd_128) == 128
    assert validate_password(pwd_15) == pwd_15
    assert validate_password(pwd_128) == pwd_128


@pytest.mark.parametrize(
    "bad_password",
    [
        "",
        "short-14-chars",
        "x" * 129,
        " " * 15,
        "\t\n   " * 4,
    ],
)
def test_validate_password_rejects_out_of_range_or_whitespace_only(bad_password: str) -> None:
    """Rechaza contraseñas < 15, > 128 o compuestas solo por espacios sin exponerlas."""
    with pytest.raises(InvalidPasswordError) as exc_info:
        validate_password(bad_password)

    if bad_password.strip():
        assert bad_password not in str(exc_info.value)


# ============================================================
# Pruebas de inmutabilidad de contratos y dobles en memoria
# ============================================================


def test_authenticated_user_and_token_payload_are_immutable() -> None:
    """Garantiza inmutabilidad de AuthenticatedUser y TokenPayload."""
    uid = uuid4()
    actor = AuthenticatedUser(user_id=uid, role=Role.ADMIN)
    payload = TokenPayload(user_id=uid, role=Role.CUSTOMER)

    with pytest.raises(FrozenInstanceError):
        actor.role = Role.CUSTOMER  # type: ignore[misc]

    with pytest.raises(FrozenInstanceError):
        payload.role = Role.ADMIN  # type: ignore[misc]


def test_in_memory_fakes_satisfy_application_ports() -> None:
    """Comprueba que los dobles en memoria cumplen los protocolos y sus contratos."""
    repo = FakeUserRepository()
    hasher = FakePasswordHasher()
    tokens = FakeTokenService()

    assert isinstance(repo, UserRepository)
    assert isinstance(hasher, PasswordHasher)
    assert isinstance(tokens, TokenService)

    uid = uuid4()
    pwd_hash = hasher.hash("ValidSyntheticPass123!")
    assert hasher.verify("ValidSyntheticPass123!", pwd_hash) is True
    assert hasher.verify("WrongSyntheticPass123!", pwd_hash) is False

    user = User(
        id=uid,
        email="  Fake.User@Example.COM ",
        password_hash=pwd_hash,
        role=Role.CUSTOMER,
        created_at=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
    )
    saved = repo.add(user)
    assert saved.id == uid
    assert repo.get_by_id(uid) == saved
    assert repo.get_by_email("FAKE.USER@example.com") == saved
    assert repo.exists_by_role(Role.CUSTOMER) is True
    assert repo.exists_by_role(Role.ADMIN) is False

    duplicate = User(
        id=uuid4(),
        email="fake.user@example.com",
        password_hash=pwd_hash,
        role=Role.CUSTOMER,
        created_at=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
    )
    with pytest.raises(EmailAlreadyExistsError):
        repo.add(duplicate)

    duplicate_id_user = User(
        id=uid,
        email="other.email@example.com",
        password_hash=pwd_hash,
        role=Role.CUSTOMER,
        created_at=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
    )
    with pytest.raises(IdentityPersistenceError):
        repo.add(duplicate_id_user)
    assert repo.get_by_id(uid) == saved

    first_admin = User(
        id=uuid4(),
        email="admin.one@example.com",
        password_hash=pwd_hash,
        role=Role.ADMIN,
        created_at=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
    )
    second_admin = User(
        id=uuid4(),
        email="admin.two@example.com",
        password_hash=pwd_hash,
        role=Role.ADMIN,
        created_at=datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc),
    )
    repo.add(first_admin)
    with pytest.raises(AdminBootstrapConflictError):
        repo.add(second_admin)

    token = tokens.create_access_token(uid, Role.CUSTOMER)
    decoded = tokens.decode_access_token(token)
    assert decoded == TokenPayload(user_id=uid, role=Role.CUSTOMER)

    with pytest.raises(InvalidTokenError):
        tokens.decode_access_token("invalid-token")


# ============================================================
# Pruebas de independencia del núcleo respecto a infraestructura
# ============================================================


def test_identity_core_has_no_external_framework_imports() -> None:
    """Comprueba mediante AST que domain y application no importan frameworks."""
    core_dirs = [
        Path("app/identity/domain"),
        Path("app/identity/application"),
        Path("app/identity/application/ports"),
    ]
    for directory in core_dirs:
        for py_file in directory.glob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top_pkg = alias.name.split(".")[0]
                        assert top_pkg not in FORBIDDEN_CORE_IMPORTS, f"{py_file} importa {top_pkg}"
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top_pkg = node.module.split(".")[0]
                    assert top_pkg not in FORBIDDEN_CORE_IMPORTS, f"{py_file} importa {top_pkg}"
