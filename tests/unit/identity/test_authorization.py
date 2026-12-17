# ============================================================
"""
@file tests/unit/identity/test_authorization.py
@author Javier Otero
@brief Pruebas unitarias de reglas de autorización por perfil (T-ID-04).

@see app/identity/application/authorization.py
@see specs/identity/spec.md
@see specs/identity/tasks.md
"""
# ============================================================

from uuid import uuid4

import pytest

from app.identity.application.authorization import authorize_role, ensure_admin, ensure_customer
from app.identity.domain.exceptions import InsufficientPermissionsError
from app.identity.domain.models import AuthenticatedUser, Role


# ============================================================
# Pruebas unitarias de autorización ADMIN y CUSTOMER
# ============================================================


def test_ensure_admin_allows_admin_and_rejects_customer() -> None:
    """Permite acceso a Role.ADMIN y rechaza Role.CUSTOMER con InsufficientPermissionsError."""
    admin = AuthenticatedUser(user_id=uuid4(), role=Role.ADMIN)
    customer = AuthenticatedUser(user_id=uuid4(), role=Role.CUSTOMER)

    assert ensure_admin(admin) is admin
    with pytest.raises(InsufficientPermissionsError):
        ensure_admin(customer)


def test_ensure_customer_allows_customer_and_rejects_admin_without_inheritance() -> None:
    """Exige Role.CUSTOMER explícitamente sin otorgar herencia automática a ADMIN."""
    customer = AuthenticatedUser(user_id=uuid4(), role=Role.CUSTOMER)
    admin = AuthenticatedUser(user_id=uuid4(), role=Role.ADMIN)

    assert ensure_customer(customer) is customer
    with pytest.raises(InsufficientPermissionsError):
        ensure_customer(admin)


def test_authorize_role_checks_exact_profile_match() -> None:
    """Verifica coincidencia exacta entre AuthenticatedUser.role y required_role."""
    admin = AuthenticatedUser(user_id=uuid4(), role=Role.ADMIN)
    customer = AuthenticatedUser(user_id=uuid4(), role=Role.CUSTOMER)

    assert authorize_role(admin, Role.ADMIN) is admin
    assert authorize_role(customer, Role.CUSTOMER) is customer

    with pytest.raises(InsufficientPermissionsError):
        authorize_role(admin, Role.CUSTOMER)
    with pytest.raises(InsufficientPermissionsError):
        authorize_role(customer, Role.ADMIN)
