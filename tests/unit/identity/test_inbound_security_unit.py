# ============================================================
"""
@file tests/unit/identity/test_inbound_security_unit.py
@author Javier Otero
@brief Pruebas unitarias de endurecimiento HTTP, SecretStr y wait_for_db (T-ID-05).

@see app/identity/adapters/inbound/schemas.py
@see app/identity/adapters/inbound/error_handlers.py
@see app/infrastructure/wait_for_db.py
"""
# ============================================================

import json

from pydantic import SecretStr
import pytest

from app.identity.adapters.inbound.error_handlers import _translate_identity_error
from app.identity.adapters.inbound.schemas import RegisterRequest
from app.identity.domain.exceptions import (
    EmailAlreadyExistsError,
    InactiveUserError,
    InsufficientPermissionsError,
    InvalidCredentialsError,
    InvalidEmailError,
    InvalidPasswordError,
    InvalidTokenError,
    RoleMismatchError,
    UserNotFoundError,
)
from app.infrastructure import wait_for_db


# ============================================================
# Pruebas unitarias de protección de secretos y coherencia de drivers
# ============================================================


def test_register_request_protects_password_with_secret_str_preserving_exact_content() -> None:
    """RegisterRequest encapsula password con SecretStr sin recortar espacios ni exponerla en repr."""
    exact_pass = "  ExactSecret!12345  "
    req = RegisterRequest(email="user@example.com", password=exact_pass)

    assert isinstance(req.password, SecretStr)
    assert req.password.get_secret_value() == exact_pass
    assert exact_pass not in repr(req)
    assert exact_pass not in str(req)


@pytest.mark.parametrize(
    ("raw_url", "expected_dsn"),
    [
        (
            "postgres://user:pass@db:5432/stockflow",
            "postgresql://user:pass@db:5432/stockflow",
        ),
        (
            "postgresql://user:pass@db:5432/stockflow",
            "postgresql://user:pass@db:5432/stockflow",
        ),
        (
            "postgresql+psycopg://user:pass@db:5432/stockflow",
            "postgresql://user:pass@db:5432/stockflow",
        ),
        (
            "postgresql+psycopg2://user:pass@db:5432/stockflow",
            "postgresql://user:pass@db:5432/stockflow",
        ),
    ],
)
def test_build_psycopg_dsn_supports_all_postgres_driver_variants(
    raw_url: str,
    expected_dsn: str,
) -> None:
    """Convierte cualquier URL PostgreSQL admitida por DatabaseSettings a DSN válido para psycopg."""
    assert wait_for_db.build_psycopg_dsn(raw_url) == expected_dsn


def test_unsupported_postgres_driver_rejected_consistently() -> None:
    """DatabaseSettings, SQLAlchemy normalizer y wait_for_db rechazan drivers no instalados."""
    from pydantic import ValidationError
    from app.infrastructure.config import DatabaseSettings
    from app.infrastructure.database import normalize_sqlalchemy_database_url

    bad_url = "postgresql+asyncpg://user:pass@db:5432/stockflow"
    with pytest.raises(ValidationError):
        DatabaseSettings(_env_file=None, DATABASE_URL=bad_url)
    with pytest.raises(ValueError):
        normalize_sqlalchemy_database_url(bad_url)
    with pytest.raises(ValueError):
        wait_for_db.build_psycopg_dsn(bad_url)


def test_wait_for_db_main_never_prints_raw_exception_credentials(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Si wait_for_database falla inesperadamente, stderr nunca incluye credenciales de la excepción."""

    def _boom() -> None:
        raise RuntimeError("connect failed postgresql://stockflow:RawWaitSecret!99@db:5432/stockflow")

    monkeypatch.setattr(wait_for_db, "wait_for_database", _boom)
    code = wait_for_db.main()

    captured = capsys.readouterr()
    assert code == 1
    assert "RawWaitSecret!99" not in captured.err
    assert "RuntimeError" in captured.err


@pytest.mark.parametrize(
    ("exc_cls", "expected_status"),
    [
        (InvalidEmailError, 422),
        (InvalidPasswordError, 422),
        (EmailAlreadyExistsError, 409),
        (InvalidCredentialsError, 401),
        (InvalidTokenError, 401),
        (UserNotFoundError, 401),
        (InactiveUserError, 401),
        (RoleMismatchError, 401),
        (InsufficientPermissionsError, 403),
    ],
)
def test_error_handler_uses_fixed_public_messages_not_raw_exception_text(
    exc_cls: type[Exception],
    expected_status: int,
) -> None:
    """Traduce excepciones de Identity usando mensajes públicos fijos sin reflejar el texto interno."""
    internal_secret = "INTERNAL_RAW_DETAIL_SHOULD_NOT_LEAK"
    resp = _translate_identity_error(exc_cls(internal_secret))
    assert resp.status_code == expected_status
    payload = json.loads(resp.body.decode("utf-8"))
    assert internal_secret not in payload["detail"]
