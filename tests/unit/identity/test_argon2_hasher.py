# ============================================================
"""
@file tests/unit/identity/test_argon2_hasher.py
@author Javier Otero
@brief Pruebas unitarias de Argon2PasswordHasher con pwdlib (T-ID-03).

@see specs/identity/spec.md
@see specs/identity/tasks.md
"""
# ============================================================

import pytest

from app.identity.adapters.outbound.argon2_hasher import Argon2PasswordHasher
from app.identity.application.ports.password_hasher import PasswordHasher


# ============================================================
# Constantes sintéticas para pruebas de hashing Argon2
# ============================================================

## @brief Contraseña sintética válida con espacios preservables para pruebas.
SYNTHETIC_PASSWORD = "  Valid Argon2 Pass! 123  "


# ============================================================
# Pruebas de generación, sales y verificación Argon2id
# ============================================================


def test_argon2_hasher_implements_port_and_generates_salted_argon2id() -> None:
    """Genera hashes Argon2id distintos por sal para la misma contraseña."""
    hasher = Argon2PasswordHasher()
    assert isinstance(hasher, PasswordHasher)

    hash_one = hasher.hash(SYNTHETIC_PASSWORD)
    hash_two = hasher.hash(SYNTHETIC_PASSWORD)

    assert hash_one != SYNTHETIC_PASSWORD
    assert hash_one.startswith("$argon2id$")
    assert hash_two.startswith("$argon2id$")
    assert hash_one != hash_two


def test_argon2_hasher_verifies_exact_content_and_rejects_wrong_passwords() -> None:
    """Valida el contenido exacto incluyendo espacios y rechaza contraseñas distintas."""
    hasher = Argon2PasswordHasher()
    stored_hash = hasher.hash(SYNTHETIC_PASSWORD)

    assert hasher.verify(SYNTHETIC_PASSWORD, stored_hash) is True
    assert hasher.verify(SYNTHETIC_PASSWORD.strip(), stored_hash) is False
    assert hasher.verify("WrongSyntheticPass123!", stored_hash) is False


@pytest.mark.parametrize(
    "malformed_hash",
    [
        "",
        "not-a-valid-hash",
        "$argon2id$corrupted$payload",
        "$2b$12$invalidprefixformat",
    ],
)
def test_argon2_hasher_handles_malformed_hashes_safely(malformed_hash: str) -> None:
    """Devuelve False ante hashes inválidos o malformados sin lanzar excepciones."""
    hasher = Argon2PasswordHasher()
    assert hasher.verify(SYNTHETIC_PASSWORD, malformed_hash) is False


def test_argon2_hasher_rejects_non_string_password_without_exposing_input() -> None:
    """Rechaza valores no cadena al hashear sin filtrar contenido sensible."""
    hasher = Argon2PasswordHasher()
    with pytest.raises(ValueError):
        hasher.hash(None)  # type: ignore[arg-type]
