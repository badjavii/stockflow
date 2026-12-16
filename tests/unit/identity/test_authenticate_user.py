# ============================================================
"""
@file tests/unit/identity/test_authenticate_user.py
@author Javier Otero
@brief Pruebas unitarias del caso de uso AuthenticateUser (T-ID-04).

@see app/identity/application/authenticate_user.py
@see specs/identity/spec.md
@see specs/identity/tasks.md
"""
# ============================================================

from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.identity.adapters.outbound.argon2_hasher import Argon2PasswordHasher
from app.identity.adapters.outbound.jwt_token_service import PyJWTTokenService
from app.identity.application.authenticate_user import _DUMMY_PASSWORD_HASH, AuthenticateUser
from app.identity.domain.exceptions import IdentityPersistenceError, InvalidCredentialsError
from app.identity.domain.models import Role, User
from tests.unit.identity.fakes import FakePasswordHasher, FakeTokenService, FakeUserRepository


# ============================================================
# Constantes y utilidades sintéticas de prueba
# ============================================================

## @brief Clave JWT sintética de 32 bytes para pruebas unitarias de autenticación.
SYNTHETIC_SECRET = "synthetic-auth-jwt-key-32-bytes!"

## @brief Contraseña válida con espacios significativos para verificar preservación exacta.
EXACT_SPACED_PASSWORD = "  ExactUserPass!123  "


def _make_user(
    *,
    email: str = "customer@example.com",
    password_hash: str,
    role: Role = Role.CUSTOMER,
    is_active: bool = True,
) -> User:
    return User(
        id=uuid4(),
        email=email,
        password_hash=password_hash,
        role=role,
        created_at=datetime(2026, 12, 16, 18, 0, tzinfo=timezone.utc),
        is_active=is_active,
    )


# ============================================================
# Pruebas unitarias de AuthenticateUser
# ============================================================


@pytest.mark.parametrize("role", [Role.ADMIN, Role.CUSTOMER])
def test_authenticate_user_succeeds_for_active_roles_with_real_crypto_adapters(role: Role) -> None:
    """Emite JWT válido para ADMIN y CUSTOMER activos normalizando el correo."""
    hasher = Argon2PasswordHasher()
    token_service = PyJWTTokenService(SYNTHETIC_SECRET)
    user = _make_user(
        email="user.role@example.com",
        password_hash=hasher.hash(EXACT_SPACED_PASSWORD),
        role=role,
        is_active=True,
    )
    repo = FakeUserRepository([user])

    token = AuthenticateUser(repo, hasher, token_service).execute(
        "  User.Role@Example.COM ",
        EXACT_SPACED_PASSWORD,
    )
    decoded = token_service.decode_access_token(token)
    assert decoded.user_id == user.id
    assert decoded.role is role


def test_authenticate_user_preserves_exact_password_whitespace() -> None:
    """Rechaza la contraseña si se omiten o alteran los espacios originales."""
    hasher = FakePasswordHasher()
    user = _make_user(password_hash=hasher.hash(EXACT_SPACED_PASSWORD))
    use_case = AuthenticateUser(FakeUserRepository([user]), hasher, FakeTokenService())

    with pytest.raises(InvalidCredentialsError):
        use_case.execute("customer@example.com", EXACT_SPACED_PASSWORD.strip())


def test_authenticate_user_rejects_uniformly_across_failure_causes_without_leaking_secrets() -> None:
    """Devuelve exactamente el mismo mensaje y excepción ante fallo por inexistencia, clave o estado."""
    hasher = FakePasswordHasher()
    active_user = _make_user(email="active@example.com", password_hash=hasher.hash(EXACT_SPACED_PASSWORD))
    inactive_user = _make_user(
        email="inactive@example.com",
        password_hash=hasher.hash(EXACT_SPACED_PASSWORD),
        is_active=False,
    )
    use_case = AuthenticateUser(
        FakeUserRepository([active_user, inactive_user]),
        hasher,
        FakeTokenService(),
    )

    failure_cases = [
        ("missing@example.com", EXACT_SPACED_PASSWORD),
        ("not-an-email", EXACT_SPACED_PASSWORD),
        ("active@example.com", "WrongPassword!12345"),
        ("inactive@example.com", EXACT_SPACED_PASSWORD),
    ]

    messages: list[str] = []
    for raw_email, raw_password in failure_cases:
        with pytest.raises(InvalidCredentialsError) as exc_info:
            use_case.execute(raw_email, raw_password)
        msg = str(exc_info.value)
        messages.append(msg)
        assert raw_password not in msg
        assert active_user.password_hash not in msg

    assert len(set(messages)) == 1


def test_authenticate_user_runs_dummy_verify_without_hashing_for_nonexistent_user() -> None:
    """Ejecuta verificación sintética en usuarios inexistentes sin invocar hash()."""

    class _SpyHasher(FakePasswordHasher):
        def __init__(self) -> None:
            self.hash_calls = 0
            self.verify_calls = 0

        def hash(self, plain_password: str) -> str:
            self.hash_calls += 1
            return super().hash(plain_password)

        def verify(self, plain_password: str, password_hash: str) -> bool:
            self.verify_calls += 1
            return super().verify(plain_password, password_hash)

    spy_hasher = _SpyHasher()
    use_case = AuthenticateUser(FakeUserRepository(), spy_hasher, FakeTokenService())

    with pytest.raises(InvalidCredentialsError):
        use_case.execute("nobody@example.com", "CandidatePassword!123")

    assert spy_hasher.verify_calls == 1
    assert spy_hasher.hash_calls == 0


def test_authenticate_user_dummy_hash_is_valid_argon2id_and_never_authenticates_missing_user() -> None:
    """El hash sintético es válido para Argon2 real y nunca autentica usuarios inexistentes."""
    real_hasher = Argon2PasswordHasher()
    assert _DUMMY_PASSWORD_HASH.startswith("$argon2id$")
    assert real_hasher.verify("synthetic-non-matching-dummy-value", _DUMMY_PASSWORD_HASH) is True
    assert real_hasher.verify("another-candidate-password!", _DUMMY_PASSWORD_HASH) is False

    use_case = AuthenticateUser(
        FakeUserRepository(),
        real_hasher,
        PyJWTTokenService(SYNTHETIC_SECRET),
    )
    for candidate_password in ("synthetic-non-matching-dummy-value", EXACT_SPACED_PASSWORD):
        with pytest.raises(InvalidCredentialsError):
            use_case.execute("nonexistent@example.com", candidate_password)


def test_authenticate_user_does_not_mask_unexpected_repository_errors() -> None:
    """Propaga fallos inesperados de persistencia sin disfrazarlos de credenciales inválidas."""

    class _BrokenRepo(FakeUserRepository):
        def get_by_email(self, email: str) -> User | None:
            raise IdentityPersistenceError("Error de conexión subyacente")

    use_case = AuthenticateUser(_BrokenRepo(), FakePasswordHasher(), FakeTokenService())

    with pytest.raises(IdentityPersistenceError):
        use_case.execute("user@example.com", EXACT_SPACED_PASSWORD)
