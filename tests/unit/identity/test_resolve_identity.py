# ============================================================
"""
@file tests/unit/identity/test_resolve_identity.py
@author Javier Otero
@brief Pruebas unitarias del caso de uso ResolveAuthenticatedUser (T-ID-04).

@see app/identity/application/resolve_identity.py
@see specs/identity/spec.md
@see specs/identity/tasks.md
"""
# ============================================================

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.identity.adapters.outbound.jwt_token_service import PyJWTTokenService
from app.identity.application.resolve_identity import ResolveAuthenticatedUser
from app.identity.domain.exceptions import (
    InactiveUserError,
    InvalidTokenError,
    RoleMismatchError,
    UserNotFoundError,
)
from app.identity.domain.models import AuthenticatedUser, Role, User
from tests.unit.identity.fakes import FakePasswordHasher, FakeTokenService, FakeUserRepository


# ============================================================
# Constantes sintéticas para resolución de identidad
# ============================================================

## @brief Clave JWT sintética de 32 bytes para pruebas unitarias de resolución.
SYNTHETIC_SECRET = "synthetic-resolve-jwt-key-32byte"


def _make_user(
    *,
    role: Role = Role.CUSTOMER,
    is_active: bool = True,
) -> User:
    return User(
        id=uuid4(),
        email=f"user-{uuid4()}@example.com",
        password_hash=FakePasswordHasher().hash("ValidPassword!12345"),
        role=role,
        created_at=datetime(2026, 12, 16, 18, 0, tzinfo=timezone.utc),
        is_active=is_active,
    )


# ============================================================
# Pruebas unitarias de ResolveAuthenticatedUser
# ============================================================


def test_resolve_identity_returns_minimal_authenticated_user_with_real_jwt() -> None:
    """Retorna únicamente AuthenticatedUser(user_id, role) cuando token y BD coinciden."""
    token_service = PyJWTTokenService(SYNTHETIC_SECRET)
    user = _make_user(role=Role.ADMIN, is_active=True)
    repo = FakeUserRepository([user])

    token = token_service.create_access_token(user.id, Role.ADMIN)
    resolved = ResolveAuthenticatedUser(token_service, repo).execute(token)

    assert type(resolved) is AuthenticatedUser
    assert resolved.user_id == user.id
    assert resolved.role is Role.ADMIN
    assert not hasattr(resolved, "password_hash")
    assert not hasattr(resolved, "email")


def test_resolve_identity_rejects_deleted_user_after_token_issuance() -> None:
    """Lanza UserNotFoundError cuando el usuario ya no existe en persistencia."""
    token_service = PyJWTTokenService(SYNTHETIC_SECRET)
    user = _make_user(role=Role.CUSTOMER)
    token = token_service.create_access_token(user.id, user.role)

    with pytest.raises(UserNotFoundError) as exc_info:
        ResolveAuthenticatedUser(token_service, FakeUserRepository()).execute(token)
    assert token not in str(exc_info.value)


def test_resolve_identity_rejects_deactivated_user() -> None:
    """Lanza InactiveUserError si la cuenta fue desactivada tras emitir el token."""
    token_service = FakeTokenService()
    user = _make_user(role=Role.CUSTOMER, is_active=False)
    token = token_service.create_access_token(user.id, Role.CUSTOMER)
    repo = FakeUserRepository([user])

    with pytest.raises(InactiveUserError) as exc_info:
        ResolveAuthenticatedUser(token_service, repo).execute(token)
    assert token not in str(exc_info.value)


def test_resolve_identity_rejects_role_mismatch_between_token_and_persistence() -> None:
    """Lanza RoleMismatchError cuando el perfil persistido difiere del claim del token."""
    token_service = PyJWTTokenService(SYNTHETIC_SECRET)
    persisted_customer = _make_user(role=Role.CUSTOMER, is_active=True)
    token_claiming_admin = token_service.create_access_token(persisted_customer.id, Role.ADMIN)

    with pytest.raises(RoleMismatchError) as exc_info:
        ResolveAuthenticatedUser(token_service, FakeUserRepository([persisted_customer])).execute(
            token_claiming_admin
        )
    assert token_claiming_admin not in str(exc_info.value)


def test_resolve_identity_rejects_expired_token_before_querying_repository() -> None:
    """Rechaza tokens inválidos o expirados con InvalidTokenError sin consultar BD."""
    past_issuer = PyJWTTokenService(
        SYNTHETIC_SECRET,
        expire_minutes=5,
        clock=lambda: datetime.now(timezone.utc) - timedelta(minutes=10),
    )
    verifier = PyJWTTokenService(SYNTHETIC_SECRET)
    expired = past_issuer.create_access_token(uuid4(), Role.CUSTOMER)

    class _FailIfQueriedRepo(FakeUserRepository):
        def get_by_id(self, user_id):  # type: ignore[override]
            raise AssertionError("No debe consultar persistencia si el token es inválido.")

    with pytest.raises(InvalidTokenError):
        ResolveAuthenticatedUser(verifier, _FailIfQueriedRepo()).execute(expired)
