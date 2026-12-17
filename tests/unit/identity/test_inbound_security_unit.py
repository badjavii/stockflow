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
import logging

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr
import pytest

from app.identity.adapters.inbound.error_handlers import (
    SanitizedExceptionMiddleware,
    SanitizedServerError,
    _translate_identity_error,
    register_identity_error_handlers,
)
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


def test_sanitized_middleware_applies_globally_across_all_module_routes(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """SanitizedExceptionMiddleware sanitiza errores inesperados en rutas de todos los módulos."""
    mini_app = FastAPI()
    register_identity_error_handlers(mini_app)
    secret_dsn = "postgresql+psycopg://user:UltraSecretPass!99@db:5432/stockflow"

    @mini_app.post("/auth/probe")
    def _auth_probe() -> None:
        raise RuntimeError(f"boom auth {secret_dsn}")

    @mini_app.get("/products/{product_id}")
    def _product_probe(product_id: str) -> None:
        raise RuntimeError(f"boom product {secret_dsn} {product_id}")

    @mini_app.post("/orders/{order_id}/confirm")
    def _order_probe(order_id: str) -> None:
        raise RuntimeError(f"boom order {secret_dsn} {order_id}")

    caplog.set_level(logging.ERROR)
    with TestClient(mini_app, raise_server_exceptions=False) as client:
        responses = [
            client.post("/auth/probe"),
            client.get("/products/CLIENT_PRODUCT_REF_111"),
            client.post("/orders/CLIENT_ORDER_REF_222/confirm"),
        ]
    for resp in responses:
        assert resp.status_code == 500
        assert resp.json() == {"detail": "Error interno del servidor."}
        assert secret_dsn not in resp.text

    with TestClient(mini_app, raise_server_exceptions=True) as strict_client:
        for method_call in (
            lambda: strict_client.post("/auth/probe"),
            lambda: strict_client.get("/products/CLIENT_PRODUCT_REF_111"),
            lambda: strict_client.post("/orders/CLIENT_ORDER_REF_222/confirm"),
        ):
            with pytest.raises(SanitizedServerError) as exc_info:
                method_call()
            assert exc_info.value.__cause__ is None
            assert secret_dsn not in str(exc_info.value)


def test_sanitized_middleware_logs_route_template_never_raw_client_path(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Los logs del middleware usan la plantilla de ruta o marcador fijo, nunca la ruta cruda cliente."""
    mini_app = FastAPI()
    register_identity_error_handlers(mini_app)

    @mini_app.post("/orders/{item_ref}/confirm")
    def _order_confirm(item_ref: str) -> None:
        raise RuntimeError("unexpected db failure")

    caplog.set_level(logging.ERROR)
    with TestClient(mini_app, raise_server_exceptions=False) as client:
        resp = client.post("/orders/CLIENT_RAW_PATH_TOKEN_999/confirm")
    assert resp.status_code == 500
    assert "/orders/{item_ref}/confirm" in caplog.text
    assert "CLIENT_RAW_PATH_TOKEN_999" not in caplog.text

    caplog.clear()

    async def _unrouted_boom(_scope, _receive, _send) -> None:
        raise RuntimeError("boom before route match")

    middleware = SanitizedExceptionMiddleware(_unrouted_boom)
    import asyncio

    with pytest.raises(SanitizedServerError):
        asyncio.run(
            middleware(
                {
                    "type": "http",
                    "method": "CUSTOM_INJECTED_METHOD",
                    "path": "/unknown/CLIENT_UNMATCHED_SECRET_888",
                },
                None,  # type: ignore[arg-type]
                None,  # type: ignore[arg-type]
            )
        )
    assert "<unmatched>" in caplog.text
    assert "CLIENT_UNMATCHED_SECRET_888" not in caplog.text
    assert "CUSTOM_INJECTED_METHOD" not in caplog.text
