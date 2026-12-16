# ============================================================
"""
@file tests/unit/identity/test_jwt_token_service.py
@author Javier Otero
@brief Pruebas unitarias del adaptador PyJWTTokenService (T-ID-04).

@see app/identity/adapters/outbound/jwt_token_service.py
@see specs/identity/spec.md
@see specs/identity/tasks.md
"""
# ============================================================

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest

from app.identity.adapters.outbound.jwt_token_service import PyJWTTokenService
from app.identity.application.ports.token_service import TokenPayload, TokenService
from app.identity.domain.exceptions import InvalidTokenError
from app.identity.domain.models import Role


# ============================================================
# Constantes sintéticas para pruebas JWT
# ============================================================

## @brief Clave sintética válida de 32 bytes exactos para firmar tokens de prueba.
SYNTHETIC_SECRET = "synthetic-jwt-secret-key-32bytes"

## @brief Segunda clave sintética válida distinta para comprobar firmas incorrectas.
ALT_SYNTHETIC_SECRET = "another-synthetic-jwt-key-32byte"


# ============================================================
# Pruebas de configuración, emisión y decodificación JWT
# ============================================================


def test_pyjwt_service_implements_port_and_round_trips_required_claims() -> None:
    """Emite y decodifica HS256 con sub, role, iat y exp obligatorios y TTL de 60 min."""
    fixed_now = datetime.now(timezone.utc).replace(microsecond=0)
    service = PyJWTTokenService(
        SYNTHETIC_SECRET,
        expire_minutes=60,
        clock=lambda: fixed_now,
    )
    assert isinstance(service, TokenService)

    user_id = uuid4()
    token = service.create_access_token(user_id, Role.CUSTOMER)
    assert isinstance(token, str)

    raw_claims = jwt.decode(token, SYNTHETIC_SECRET, algorithms=["HS256"])
    assert set(raw_claims.keys()) >= {"sub", "role", "iat", "exp"}
    assert raw_claims["sub"] == str(user_id)
    assert raw_claims["role"] == "CUSTOMER"
    assert isinstance(raw_claims["iat"], int)
    assert isinstance(raw_claims["exp"], int)
    assert raw_claims["iat"] == int(fixed_now.timestamp())
    assert raw_claims["exp"] == int((fixed_now + timedelta(minutes=60)).timestamp())

    decoded = service.decode_access_token(token)
    assert isinstance(decoded, TokenPayload)
    assert decoded.user_id == user_id
    assert decoded.role is Role.CUSTOMER


def test_pyjwt_service_supports_custom_expire_minutes() -> None:
    """Respeta TTL configurable distinto del predeterminado de 60 minutos."""
    fixed_now = datetime.now(timezone.utc).replace(microsecond=0)
    service = PyJWTTokenService(
        SYNTHETIC_SECRET,
        expire_minutes=15,
        clock=lambda: fixed_now,
    )
    token = service.create_access_token(uuid4(), Role.ADMIN)
    claims = jwt.decode(token, SYNTHETIC_SECRET, algorithms=["HS256"])
    assert claims["exp"] - claims["iat"] == 15 * 60
    assert claims["role"] == "ADMIN"


@pytest.mark.parametrize(
    "bad_secret",
    [
        "",
        "short-key",
        "31-bytes-synthetic-secret-key!!",
        "á" * 15,  # 30 bytes UTF-8 (< 32)
    ],
)
def test_pyjwt_service_rejects_short_secret_without_exposing_key(bad_secret: str) -> None:
    """Exige al menos 32 bytes para la clave JWT sin exponer su valor."""
    with pytest.raises(ValueError) as exc_info:
        PyJWTTokenService(bad_secret)
    if bad_secret:
        assert bad_secret not in str(exc_info.value)


def test_pyjwt_service_protects_secret_in_repr_and_rejects_non_hs256_algorithm() -> None:
    """Impide exponer el secreto en repr() y rechaza algoritmos distintos a HS256."""
    service = PyJWTTokenService(SYNTHETIC_SECRET)
    assert SYNTHETIC_SECRET not in repr(service)
    assert SYNTHETIC_SECRET not in str(service)

    for bad_alg in ("HS384", "HS512", "RS256", "none"):
        with pytest.raises(ValueError):
            PyJWTTokenService(SYNTHETIC_SECRET, algorithm=bad_alg)


def test_pyjwt_service_rejects_expired_token_without_sleep() -> None:
    """Rechaza tokens cuya fecha exp controlada ya venció sin esperas artificiales."""
    past_now = datetime.now(timezone.utc) - timedelta(minutes=65)
    issuer = PyJWTTokenService(
        SYNTHETIC_SECRET,
        expire_minutes=60,
        clock=lambda: past_now,
    )
    expired_token = issuer.create_access_token(uuid4(), Role.CUSTOMER)

    verifier = PyJWTTokenService(SYNTHETIC_SECRET, expire_minutes=60)
    with pytest.raises(InvalidTokenError) as exc_info:
        verifier.decode_access_token(expired_token)

    assert expired_token not in str(exc_info.value)
    assert SYNTHETIC_SECRET not in str(exc_info.value)


def test_pyjwt_service_clock_checks_future_expiration_and_keeps_pyjwt_checks_active() -> None:
    """Reloj inyectado detecta expiración sin esperas y PyJWT mantiene sus validaciones activas."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    issuer = PyJWTTokenService(SYNTHETIC_SECRET, expire_minutes=10, clock=lambda: now)
    token = issuer.create_access_token(uuid4(), Role.CUSTOMER)

    expired_verifier = PyJWTTokenService(
        SYNTHETIC_SECRET,
        expire_minutes=10,
        clock=lambda: now + timedelta(minutes=11),
    )
    with pytest.raises(InvalidTokenError):
        expired_verifier.decode_access_token(token)

    past_time = datetime(2020, 1, 1, 12, 0, tzinfo=timezone.utc)
    past_issuer = PyJWTTokenService(SYNTHETIC_SECRET, expire_minutes=60, clock=lambda: past_time)
    past_token = past_issuer.create_access_token(uuid4(), Role.CUSTOMER)
    pinned_past_verifier = PyJWTTokenService(
        SYNTHETIC_SECRET,
        expire_minutes=60,
        clock=lambda: past_time + timedelta(minutes=5),
    )
    with pytest.raises(InvalidTokenError):
        pinned_past_verifier.decode_access_token(past_token)


def test_pyjwt_service_rejects_tampered_wrong_signature_and_wrong_algorithm_tokens() -> None:
    """Rechaza firmas ajenas, manipulaciones de carga útil, alg=none y HS384."""
    verifier = PyJWTTokenService(SYNTHETIC_SECRET)
    other_signer = PyJWTTokenService(ALT_SYNTHETIC_SECRET)
    user_id = uuid4()

    wrong_key_token = other_signer.create_access_token(user_id, Role.ADMIN)
    valid_token = verifier.create_access_token(user_id, Role.CUSTOMER)
    header, payload_b64, sig = valid_token.split(".")
    tampered_token = f"{header}.{payload_b64}.{sig[:-4]}AAAA"

    now = datetime.now(timezone.utc)
    hs384_key = "synthetic-48byte-key-for-hs384-algorithm-check!!"
    hs384_verifier = PyJWTTokenService(hs384_key)
    hs384_token = jwt.encode(
        {
            "sub": str(user_id),
            "role": "ADMIN",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=30)).timestamp()),
        },
        hs384_key,
        algorithm="HS384",
    )
    alg_none_token = jwt.encode(
        {
            "sub": str(user_id),
            "role": "ADMIN",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(minutes=30)).timestamp()),
        },
        "",
        algorithm="none",
    )

    with pytest.raises(InvalidTokenError):
        hs384_verifier.decode_access_token(hs384_token)

    for bad_token in (wrong_key_token, tampered_token, alg_none_token, "", "   ", "malformed"):
        with pytest.raises(InvalidTokenError) as exc_info:
            verifier.decode_access_token(bad_token)
        if bad_token.strip():
            assert bad_token not in str(exc_info.value)
        assert SYNTHETIC_SECRET not in str(exc_info.value)


@pytest.mark.parametrize("missing_claim", ["sub", "role", "iat", "exp"])
def test_pyjwt_service_rejects_token_missing_required_claim(missing_claim: str) -> None:
    """Exige presencia de todos los claims obligatorios sub, role, iat y exp."""
    now = datetime.now(timezone.utc)
    claims: dict[str, object] = {
        "sub": str(uuid4()),
        "role": "CUSTOMER",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=30)).timestamp()),
    }
    del claims[missing_claim]
    token = jwt.encode(claims, SYNTHETIC_SECRET, algorithm="HS256")

    verifier = PyJWTTokenService(SYNTHETIC_SECRET)
    with pytest.raises(InvalidTokenError):
        verifier.decode_access_token(token)


@pytest.mark.parametrize(
    "bad_overrides",
    [
        {"sub": "not-a-valid-uuid"},
        {"sub": 12345},
        {"role": "SUPERADMIN"},
        {"role": ""},
        {"role": 1},
        {"iat": True},
        {"exp": True},
        {"iat": "not-a-timestamp"},
        {"exp": "1700000000"},
        {"iat": [1700000000]},
        {"exp": {"ts": 1}},
        {"iat": None},
        {"exp": None},
        {"iat": 0},
        {"iat": -100},
        {"exp": 10**400},
        {"iat": 10**400},
        {"exp": float("inf")},
        {"exp": float("-inf")},
        {"exp": float("nan")},
        {"iat": float("inf")},
        {"iat": float("-inf")},
        {"iat": float("nan")},
        {
            "iat": int((datetime.now(timezone.utc) + timedelta(minutes=30)).timestamp()),
            "exp": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp()),
        },
        {
            "iat": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp()),
            "exp": int((datetime.now(timezone.utc) + timedelta(minutes=30)).timestamp()),
        },
    ],
)
def test_pyjwt_service_rejects_invalid_claim_types_values_and_incoherent_times(
    bad_overrides: dict[str, object],
) -> None:
    """Rechaza UUID inválido, rol desconocido y valores temporales incoherentes o no numéricos."""
    now = datetime.now(timezone.utc)
    claims: dict[str, object] = {
        "sub": str(uuid4()),
        "role": "CUSTOMER",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=30)).timestamp()),
    }
    claims.update(bad_overrides)
    token = jwt.encode(claims, SYNTHETIC_SECRET, algorithm="HS256")

    verifier = PyJWTTokenService(SYNTHETIC_SECRET)
    with pytest.raises(InvalidTokenError) as exc_info:
        verifier.decode_access_token(token)
    assert token not in str(exc_info.value)
