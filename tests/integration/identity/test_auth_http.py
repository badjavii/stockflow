# ============================================================
"""
@file tests/integration/identity/test_auth_http.py
@author Javier Otero
@brief Pruebas HTTP integrales de Identity & Access sobre FastAPI y PostgreSQL 17 (T-ID-05).

@see app/identity/adapters/inbound/router.py
@see app/identity/adapters/inbound/dependencies.py
@see app/identity/adapters/inbound/error_handlers.py
@see specs/identity/spec.md
@see specs/identity/tasks.md
"""
# ============================================================

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import logging
from threading import Barrier
import traceback
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, FastAPI, Query
from fastapi.testclient import TestClient
import jwt
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.identity.adapters.inbound.bootstrap_cli import run_bootstrap
from app.identity.adapters.inbound.dependencies import (
    get_current_user,
    get_db_session,
    get_session_factory,
    get_settings_dependency,
    require_admin,
    require_customer,
)
from app.identity.adapters.outbound.jwt_token_service import PyJWTTokenService
from app.identity.adapters.outbound.persistence.models import UserModel
from app.identity.domain.models import AuthenticatedUser, Role
from app.infrastructure.config import Settings
from app.infrastructure.database import session_scope
from app.main import app as production_app
from app.main import create_app


# ============================================================
# Constantes sintéticas para pruebas HTTP integrales
# ============================================================

## @brief Clave JWT sintética de 32 bytes usada en pruebas HTTP aisladas.
HTTP_TEST_JWT_SECRET = "synthetic-http-jwt-secret-key32!"

## @brief Contraseña administrativa sintética para bootstrap previo a login HTTP.
HTTP_TEST_ADMIN_EMAIL = "admin.http@example.com"
HTTP_TEST_ADMIN_PASS = "HttpAdminPassword!123"

## @brief Contraseña válida con espacios significativos para verificar preservación exacta.
HTTP_TEST_USER_PASS = "  ValidHttpCustomer!15  "


def _make_test_settings(db_url: str, *, expire_minutes: int = 60) -> Settings:
    return Settings(
        _env_file=None,
        DATABASE_URL=db_url,
        JWT_SECRET_KEY=HTTP_TEST_JWT_SECRET,
        JWT_EXPIRE_MINUTES=expire_minutes,
        ADMIN_EMAIL=HTTP_TEST_ADMIN_EMAIL,
        ADMIN_PASSWORD=HTTP_TEST_ADMIN_PASS,
    )


def _build_protected_test_router() -> APIRouter:
    """Rutas temporales exclusivas de prueba para verificar dependencias de autorización."""
    test_router = APIRouter(prefix="/_test", tags=["test-only"])

    @test_router.get("/identity")
    def protected_identity(
        current_user: Annotated[AuthenticatedUser, Depends(get_current_user)],
        spoofed_user_id: UUID | None = Query(default=None),
    ) -> dict[str, str]:
        return {
            "user_id": str(current_user.user_id),
            "role": current_user.role.value,
            "ignored_spoof": str(spoofed_user_id or ""),
        }

    @test_router.get("/admin-only")
    def protected_admin(
        current_user: Annotated[AuthenticatedUser, Depends(require_admin)],
    ) -> dict[str, str]:
        return {"user_id": str(current_user.user_id), "role": current_user.role.value}

    @test_router.get("/customer-only")
    def protected_customer(
        current_user: Annotated[AuthenticatedUser, Depends(require_customer)],
    ) -> dict[str, str]:
        return {"user_id": str(current_user.user_id), "role": current_user.role.value}

    @test_router.get("/session-id")
    def inspected_session(
        session: Annotated[Session, Depends(get_db_session)],
    ) -> dict[str, bool]:
        return {"active": session is not None}

    return test_router


@pytest.fixture
def http_app_and_client(
    pg_session_factory: sessionmaker[Session],
    isolated_test_database_url: str,
):
    """Construye una instancia aislada de FastAPI acoplada a PostgreSQL 17 temporal."""
    settings = _make_test_settings(isolated_test_database_url)
    test_app: FastAPI = create_app()
    test_app.include_router(_build_protected_test_router())
    test_app.dependency_overrides[get_settings_dependency] = lambda: settings
    test_app.dependency_overrides[get_session_factory] = lambda: pg_session_factory

    with TestClient(test_app, raise_server_exceptions=False) as client:
        yield test_app, client


# ============================================================
# Pruebas HTTP: /health, /auth/register, /auth/token y dependencias
# ============================================================


def test_production_app_exposes_only_expected_routes_and_keeps_health() -> None:
    """Verifica /health, rutas integradas de Identity/Inventory/Orders y ausencia de rutas simuladas."""
    expected_paths = {
        "/health",
        "/auth/register",
        "/auth/token",
        "/products",
        "/products/{product_id}",
        "/orders/{order_id}/items",
        "/orders/{order_id}/confirm",
    }
    fresh_paths = set(create_app().openapi()["paths"].keys())
    assert fresh_paths == expected_paths

    app_paths = set(production_app.openapi()["paths"].keys())
    assert expected_paths <= app_paths
    assert "/auth/me" not in app_paths
    assert "/orders" not in app_paths
    assert "/orders/{order_id}" not in app_paths
    assert not any(path.startswith("/_test") for path in app_paths)

    with TestClient(production_app) as client:
        health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}


def test_register_persists_customer_with_argon2_commit_and_rejects_duplicates(
    http_app_and_client: tuple[FastAPI, TestClient],
    pg_session_factory: sessionmaker[Session],
) -> None:
    """POST /auth/register confirma en PostgreSQL, devuelve 201 sin secretos y rechaza duplicados con 409."""
    _, client = http_app_and_client
    payload = {"email": "  New.Customer@Example.COM ", "password": HTTP_TEST_USER_PASS}

    created_resp = client.post("/auth/register", json=payload)
    assert created_resp.status_code == 201
    body = created_resp.json()
    assert set(body.keys()) == {"id", "email", "role", "created_at"}
    assert body["email"] == "new.customer@example.com"
    assert body["role"] == "CUSTOMER"
    assert HTTP_TEST_USER_PASS not in created_resp.text

    user_uuid = UUID(body["id"])
    with session_scope(pg_session_factory) as session:
        row = session.scalar(select(UserModel).where(UserModel.id == user_uuid))
        assert row is not None
        assert row.email == "new.customer@example.com"
        assert row.role == "CUSTOMER"
        assert row.is_active is True
        assert row.hashed_password.startswith("$argon2id$")
        assert row.hashed_password != HTTP_TEST_USER_PASS

    dup_resp = client.post(
        "/auth/register",
        json={"email": "new.customer@example.com", "password": HTTP_TEST_USER_PASS},
    )
    assert dup_resp.status_code == 409
    assert "detail" in dup_resp.json()
    assert HTTP_TEST_USER_PASS not in dup_resp.text


def test_concurrent_http_register_same_email_returns_single_201_and_409(
    http_app_and_client: tuple[FastAPI, TestClient],
    pg_session_factory: sessionmaker[Session],
) -> None:
    """Registros HTTP concurrentes con igual correo producen un 201 y un 409 sin duplicar filas."""
    _, client = http_app_and_client
    barrier = Barrier(2)

    def _post_register(email: str) -> int:
        barrier.wait(timeout=10)
        resp = client.post(
            "/auth/register",
            json={"email": email, "password": "ConcurrentHttpPass!15"},
        )
        return resp.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = sorted(
            pool.map(
                _post_register,
                ("  Parallel.Reg@Example.COM ", "parallel.reg@example.com"),
            )
        )

    assert statuses == [201, 409]
    with session_scope(pg_session_factory) as session:
        rows = session.scalars(
            select(UserModel).where(UserModel.email == "parallel.reg@example.com")
        ).all()
        assert len(rows) == 1


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"email": "bad-email", "password": HTTP_TEST_USER_PASS},
        {"email": "valid.short@example.com", "password": "short-14-chars"},
        {"email": "valid.long@example.com", "password": "x" * 129},
        {"email": "valid.spaces@example.com", "password": " " * 15},
        {"email": "escalate@example.com", "password": HTTP_TEST_USER_PASS, "role": "ADMIN"},
        {
            "email": "extra.secret@example.com",
            "password": HTTP_TEST_USER_PASS,
            "client_secret_probe_key": "SensitiveSecretProbeValue!999",
        },
        {"email": "only.email@example.com"},
    ],
)
def test_register_rejects_invalid_and_extra_fields_422_without_leaking_secrets(
    http_app_and_client: tuple[FastAPI, TestClient],
    pg_session_factory: sessionmaker[Session],
    bad_payload: dict[str, object],
) -> None:
    """Rechaza entradas inválidas o campos extra con 422 sin exponer contraseñas ni claves cliente."""
    _, client = http_app_and_client
    resp = client.post("/auth/register", json=bad_payload)
    assert resp.status_code == 422
    assert "detail" in resp.json()
    text = resp.text
    for sensitive in (
        HTTP_TEST_USER_PASS,
        "short-14-chars",
        "x" * 129,
        "SensitiveSecretProbeValue!999",
        "client_secret_probe_key",
    ):
        assert sensitive not in text

    with session_scope(pg_session_factory) as session:
        assert session.scalars(select(UserModel)).all() == []


def test_register_commit_failure_does_not_return_201_or_leak_db_url(
    isolated_test_database_url: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Un fallo en commit revierte, retorna 500, no filtra credenciales en logs ni al propagar."""
    settings = _make_test_settings(isolated_test_database_url)
    test_app = create_app()
    test_app.dependency_overrides[get_settings_dependency] = lambda: settings

    class _FailingCommitSession:
        def begin_nested(self):
            class _NoopCtx:
                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    return False

            return _NoopCtx()

        def scalar(self, *args, **kwargs):
            return None

        def add(self, obj):
            return None

        def flush(self):
            return None

        def refresh(self, obj):
            return None

        def commit(self):
            raise RuntimeError(f"DB commit failed on {isolated_test_database_url} test_pass_only")

        def rollback(self):
            self.rolled_back = True

        def close(self):
            self.closed = True

    failing_session = _FailingCommitSession()
    test_app.dependency_overrides[get_session_factory] = lambda: (lambda: failing_session)

    caplog.set_level(logging.ERROR)
    with TestClient(test_app, raise_server_exceptions=False) as client:
        resp = client.post(
            "/auth/register",
            json={"email": "commit.fail@example.com", "password": HTTP_TEST_USER_PASS},
        )

    assert resp.status_code == 500
    assert resp.json() == {"detail": "Error interno del servidor."}
    assert isolated_test_database_url not in resp.text
    assert "test_pass_only" not in resp.text
    assert HTTP_TEST_USER_PASS not in resp.text
    assert getattr(failing_session, "rolled_back", False) is True
    assert getattr(failing_session, "closed", False) is True

    # Verifica diagnóstico seguro en logs sin exponer secretos ni URLs
    assert "RuntimeError" in caplog.text
    assert isolated_test_database_url not in caplog.text
    assert "test_pass_only" not in caplog.text
    assert HTTP_TEST_USER_PASS not in caplog.text

    # Verifica que ServerErrorMiddleware propaga excepción sanitizada sin causa ni credenciales
    with TestClient(test_app, raise_server_exceptions=True) as strict_client:
        with pytest.raises(Exception) as exc_info:
            strict_client.post(
                "/auth/register",
                json={"email": "commit.fail@example.com", "password": HTTP_TEST_USER_PASS},
            )
    formatted_tb = "".join(
        traceback.format_exception(type(exc_info.value), exc_info.value, exc_info.value.__traceback__)
    )
    assert isolated_test_database_url not in formatted_tb
    assert "test_pass_only" not in formatted_tb
    assert "RuntimeError" in formatted_tb


def test_oauth2_token_login_and_uniform_401_and_422_handling(
    http_app_and_client: tuple[FastAPI, TestClient],
    pg_session_factory: sessionmaker[Session],
    isolated_test_database_url: str,
) -> None:
    """POST /auth/token emite JWT para ADMIN/CUSTOMER, evita caché y unifica 401 con WWW-Authenticate."""
    _, client = http_app_and_client
    settings = _make_test_settings(isolated_test_database_url)
    assert run_bootstrap(settings, session_factory=pg_session_factory) == 0

    reg_resp = client.post(
        "/auth/register",
        json={"email": "active.customer@example.com", "password": HTTP_TEST_USER_PASS},
    )
    assert reg_resp.status_code == 201
    customer_id = reg_resp.json()["id"]

    # Login exitoso CUSTOMER y ADMIN
    cust_login = client.post(
        "/auth/token",
        data={"username": "  Active.Customer@Example.COM ", "password": HTTP_TEST_USER_PASS},
    )
    assert cust_login.status_code == 200
    assert cust_login.headers.get("cache-control") == "no-store"
    assert cust_login.headers.get("pragma") == "no-cache"
    cust_token = cust_login.json()["access_token"]
    assert cust_login.json()["token_type"] == "bearer"
    cust_claims = jwt.decode(cust_token, HTTP_TEST_JWT_SECRET, algorithms=["HS256"])
    assert cust_claims["sub"] == customer_id
    assert cust_claims["role"] == "CUSTOMER"
    assert {"sub", "role", "iat", "exp"} <= set(cust_claims.keys())

    admin_login = client.post(
        "/auth/token",
        data={"username": HTTP_TEST_ADMIN_EMAIL, "password": HTTP_TEST_ADMIN_PASS},
    )
    assert admin_login.status_code == 200
    assert admin_login.headers.get("cache-control") == "no-store"
    admin_claims = jwt.decode(
        admin_login.json()["access_token"], HTTP_TEST_JWT_SECRET, algorithms=["HS256"]
    )
    assert admin_claims["role"] == "ADMIN"

    # Usuario inactivo -> 401 uniforme en login
    client.post(
        "/auth/register",
        json={"email": "inactive.customer@example.com", "password": HTTP_TEST_USER_PASS},
    )
    with session_scope(pg_session_factory) as session:
        inactive_row = session.scalar(
            select(UserModel).where(UserModel.email == "inactive.customer@example.com")
        )
        assert inactive_row is not None
        inactive_row.is_active = False

    bad_logins = [
        {"username": "nobody@example.com", "password": HTTP_TEST_USER_PASS},
        {"username": "active.customer@example.com", "password": "WrongCustomerPass!15"},
        {"username": "inactive.customer@example.com", "password": HTTP_TEST_USER_PASS},
    ]
    details: list[str] = []
    for form_data in bad_logins:
        resp = client.post("/auth/token", data=form_data)
        assert resp.status_code == 401
        assert resp.headers.get("www-authenticate") == "Bearer"
        details.append(resp.json()["detail"])
        assert str(form_data["password"]) not in resp.text
        assert HTTP_TEST_JWT_SECRET not in resp.text
    assert len(set(details)) == 1

    # Formulario incompleto -> 422 sin exponer credenciales
    incomplete = client.post("/auth/token", data={"password": HTTP_TEST_USER_PASS})
    assert incomplete.status_code == 422
    assert HTTP_TEST_USER_PASS not in incomplete.text


def test_security_dependencies_enforce_401_403_and_reliable_user_id(
    http_app_and_client: tuple[FastAPI, TestClient],
    pg_session_factory: sessionmaker[Session],
    isolated_test_database_url: str,
) -> None:
    """Verifica get_current_user, require_admin y require_customer ante 401/403 y vigencia en BD."""
    _, client = http_app_and_client
    settings = _make_test_settings(isolated_test_database_url)
    assert run_bootstrap(settings, session_factory=pg_session_factory) == 0

    cust_reg = client.post(
        "/auth/register",
        json={"email": "deps.customer@example.com", "password": HTTP_TEST_USER_PASS},
    )
    assert cust_reg.status_code == 201
    cust_id = cust_reg.json()["id"]

    cust_token = client.post(
        "/auth/token",
        data={"username": "deps.customer@example.com", "password": HTTP_TEST_USER_PASS},
    ).json()["access_token"]
    admin_token = client.post(
        "/auth/token",
        data={"username": HTTP_TEST_ADMIN_EMAIL, "password": HTTP_TEST_ADMIN_PASS},
    ).json()["access_token"]

    # Identidad confiable ignora UUID suplantado del cliente (CA-ID-16)
    spoof_id = str(uuid4())
    me_resp = client.get(
        f"/_test/identity?spoofed_user_id={spoof_id}",
        headers={"Authorization": f"Bearer {cust_token}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["user_id"] == cust_id
    assert me_resp.json()["role"] == "CUSTOMER"

    # Autorización cruzada -> 403 (CA-ID-15)
    assert (
        client.get("/_test/admin-only", headers={"Authorization": f"Bearer {admin_token}"}).status_code
        == 200
    )
    cust_to_admin = client.get(
        "/_test/admin-only", headers={"Authorization": f"Bearer {cust_token}"}
    )
    assert cust_to_admin.status_code == 403

    assert (
        client.get("/_test/customer-only", headers={"Authorization": f"Bearer {cust_token}"}).status_code
        == 200
    )
    admin_to_cust = client.get(
        "/_test/customer-only", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert admin_to_cust.status_code == 403

    # Tokens ausentes, esquema no Bearer, malformados, firma errónea, claims faltantes o expirados -> 401
    past_token = PyJWTTokenService(
        HTTP_TEST_JWT_SECRET,
        expire_minutes=5,
        clock=lambda: datetime.now(timezone.utc) - timedelta(minutes=10),
    ).create_access_token(UUID(cust_id), Role.CUSTOMER)
    wrong_sig_token = PyJWTTokenService("another-synthetic-jwt-key-32byte").create_access_token(
        UUID(cust_id), Role.CUSTOMER
    )
    incomplete_claims_token = jwt.encode(
        {"sub": cust_id, "iat": int(datetime.now(timezone.utc).timestamp())},
        HTTP_TEST_JWT_SECRET,
        algorithm="HS256",
    )

    invalid_auth_headers: list[dict[str, str]] = [
        {},
        {"Authorization": f"Basic {cust_token}"},
        {"Authorization": "Bearer malformed.jwt.token"},
        {"Authorization": f"Bearer {past_token}"},
        {"Authorization": f"Bearer {wrong_sig_token}"},
        {"Authorization": f"Bearer {incomplete_claims_token}"},
    ]
    for headers in invalid_auth_headers:
        resp = client.get("/_test/identity", headers=headers)
        assert resp.status_code == 401
        assert resp.headers.get("www-authenticate") == "Bearer"
        assert HTTP_TEST_JWT_SECRET not in resp.text
        if "Authorization" in headers:
            raw_token = headers["Authorization"].split(" ", 1)[-1]
            assert raw_token not in resp.text

    # Cambio de rol en BD posterior al token -> 401 (RoleMismatchError)
    with session_scope(pg_session_factory) as session:
        row = session.scalar(select(UserModel).where(UserModel.id == UUID(cust_id)))
        assert row is not None
        # Desactivación posterior al token -> 401 (InactiveUserError)
        row.is_active = False

    deactivated_resp = client.get(
        "/_test/identity", headers={"Authorization": f"Bearer {cust_token}"}
    )
    assert deactivated_resp.status_code == 401
    assert deactivated_resp.headers.get("www-authenticate") == "Bearer"

    # Reactivar CUSTOMER y verificar rechazo 401 tras cambiar realmente su rol en PostgreSQL
    with session_scope(pg_session_factory) as session:
        row = session.scalar(select(UserModel).where(UserModel.id == UUID(cust_id)))
        assert row is not None
        row.is_active = True

    # 1) ADMIN degradado realmente a CUSTOMER en PostgreSQL invalida su admin_token previo -> 401
    with session_scope(pg_session_factory) as session:
        admin_row = session.scalar(select(UserModel).where(UserModel.role == "ADMIN"))
        assert admin_row is not None
        admin_row.role = "CUSTOMER"

    demoted_admin_resp = client.get(
        "/_test/identity", headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert demoted_admin_resp.status_code == 401
    assert demoted_admin_resp.headers.get("www-authenticate") == "Bearer"

    # 2) CUSTOMER promovido a único ADMIN en PostgreSQL invalida su cust_token previo -> 401
    with session_scope(pg_session_factory) as session:
        row = session.scalar(select(UserModel).where(UserModel.id == UUID(cust_id)))
        assert row is not None
        row.role = "ADMIN"

    promoted_cust_resp = client.get(
        "/_test/identity", headers={"Authorization": f"Bearer {cust_token}"}
    )
    assert promoted_cust_resp.status_code == 401
    assert promoted_cust_resp.headers.get("www-authenticate") == "Bearer"

    # Usuario eliminado tras emitir token -> 401 (UserNotFoundError)
    with session_scope(pg_session_factory) as session:
        row = session.scalar(select(UserModel).where(UserModel.id == UUID(cust_id)))
        assert row is not None
        session.delete(row)

    deleted_resp = client.get(
        "/_test/identity", headers={"Authorization": f"Bearer {cust_token}"}
    )
    assert deleted_resp.status_code == 401
    assert deleted_resp.headers.get("www-authenticate") == "Bearer"


def test_engine_reused_and_sessions_isolated_across_requests(
    pg_session_factory: sessionmaker[Session],
    isolated_test_database_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reutiliza un único Engine por app, entrega Session independientes y ejecuta dispose() al cerrar."""
    settings = _make_test_settings(isolated_test_database_url)
    test_app = create_app()
    test_app.include_router(_build_protected_test_router())
    test_app.dependency_overrides[get_settings_dependency] = lambda: settings

    created_sessions: list[Session] = []
    from app.identity.adapters.inbound import dependencies as deps_mod

    real_create_factory = deps_mod.create_session_factory

    def _instrumented_create_factory(engine):
        real_factory = real_create_factory(engine)

        def _tracking_factory() -> Session:
            session = real_factory()
            created_sessions.append(session)
            return session

        return _tracking_factory

    monkeypatch.setattr(deps_mod, "create_session_factory", _instrumented_create_factory)

    disposed_engines: list[object] = []
    with TestClient(test_app) as client:
        r1 = client.get("/_test/session-id")
        engine_after_r1 = test_app.state.db_engine
        original_dispose = engine_after_r1.dispose

        def _tracking_dispose() -> None:
            disposed_engines.append(engine_after_r1)
            original_dispose()

        monkeypatch.setattr(engine_after_r1, "dispose", _tracking_dispose)

        r2 = client.get("/_test/session-id")
        engine_after_r2 = test_app.state.db_engine

        assert r1.status_code == 200
        assert r2.status_code == 200
        assert engine_after_r1 is engine_after_r2
        assert len(created_sessions) == 2
        assert created_sessions[0] is not created_sessions[1]

    assert disposed_engines == [engine_after_r1]
