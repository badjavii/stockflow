# ============================================================
"""
@file tests/unit/inventory/test_products_http.py
@author Gustavo Morales, Javier Otero
@brief Comprueba el contrato HTTP unitario de productos sin PostgreSQL.
@details Sustituye la identidad y el repositorio mediante overrides de FastAPI.
@see specs/inventory/RN-08/task.md
@see specs/integration/plan.md
"""
# ============================================================

from unittest import TestCase
from unittest.mock import Mock
from uuid import uuid4

from fastapi import Depends
from fastapi.testclient import TestClient

from app.identity.adapters.inbound.dependencies import (
    get_current_user,
    get_settings_dependency,
    oauth2_scheme,
)
from app.identity.domain.exceptions import InvalidTokenError
from app.identity.domain.models import AuthenticatedUser, Role
from app.infrastructure.config import Settings
from app.inventory.adapters.inbound.http.router import get_repository
from app.main import create_app


def _unit_test_settings() -> Settings:
    """@brief Provee Settings sintéticos para probar rechazo Bearer sin archivo .env."""
    return Settings(
        _env_file=None,
        DATABASE_URL="postgresql+psycopg://unit:unitpass@localhost:5432/unit_unused",
        JWT_SECRET_KEY="unit-synthetic-jwt-secret-key-32!",
        ADMIN_EMAIL="unit.admin@example.com",
        ADMIN_PASSWORD="UnitSyntheticAdminPass!123",
    )


class ProductHttpTests(TestCase):
    """
    @brief Valida permisos y respuestas de las rutas registradas sin base de datos.
    @details Los overrides de prueba simulan únicamente identidad resuelta y repositorio.
    """

    def test_default_denies_access(self):
        """@brief Ninguna ruta acepta credenciales ausentes o inválidas en Identity real."""
        test_app = create_app()
        test_app.dependency_overrides[get_settings_dependency] = _unit_test_settings
        with TestClient(test_app) as client:
            for path in ("/products", f"/products/{uuid4()}"):
                for headers in ({}, {"Authorization": "Bearer untrusted"}):
                    response = client.get(path, headers=headers)
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.headers["www-authenticate"], "Bearer")
                    self.assertNotIn("untrusted", response.text)

    def test_catalog_permissions(self):
        """@brief Verifica alta, consulta y rechazos sin escritura adicional."""
        test_app = create_app()
        repo = Mock()
        actors = {
            "CUSTOMER": AuthenticatedUser(user_id=uuid4(), role=Role.CUSTOMER),
            "ADMIN": AuthenticatedUser(user_id=uuid4(), role=Role.ADMIN),
        }

        def fake_current_user(token: str = Depends(oauth2_scheme)) -> AuthenticatedUser:
            actor = actors.get(token)
            if actor is None:
                raise InvalidTokenError("Invalid unit test token")
            return actor

        test_app.dependency_overrides[get_current_user] = fake_current_user
        test_app.dependency_overrides[get_repository] = lambda: repo
        data = {"name": "Caja", "stock": 0, "price": "3.50"}
        with TestClient(test_app) as client:
            for token in ("invalid", "expired"):
                client.headers["Authorization"] = f"Bearer {token}"
                denied = client.post("/products", json=data)
                self.assertEqual(denied.status_code, 401)
                self.assertEqual(denied.headers["www-authenticate"], "Bearer")
                self.assertNotIn(token, denied.text)
            client.headers["Authorization"] = "Bearer CUSTOMER"
            self.assertEqual(client.post("/products", json={**data, "role": "ADMIN"}).status_code, 403)
            client.headers["Authorization"] = "Bearer ADMIN"
            for stock in (-1, True, 1.5, 2_147_483_648):
                self.assertEqual(client.post("/products", json={**data, "stock": stock}).status_code, 422)
            for bad_fields in (
                {"price": "0.00"},
                {"price": "-1.00"},
                {"price": "NaN"},
                {"price": "Infinity"},
                {"price": "0.001"},
                {"price": "10000000000.00"},
                {"name": "   "},
            ):
                self.assertEqual(
                    client.post("/products", json={**data, **bad_fields}).status_code,
                    422,
                )
            repo.add.assert_not_called()
            response = client.post("/products", json=data)
            self.assertEqual(response.status_code, 201)
            product = repo.add.call_args.args[0]
            repo.list_all.return_value = [product]
            repo.get_by_id.return_value = product
            for role in actors:
                client.headers["Authorization"] = f"Bearer {role}"
                self.assertEqual(client.get("/products").json(), [response.json()])
                self.assertEqual(client.get(f"/products/{product.id}").json()["stock"], 0)
            repo.get_by_id.return_value = None
            self.assertEqual(client.get(f"/products/{uuid4()}").status_code, 404)
            self.assertEqual(client.get("/products/bad").status_code, 422)
            repo.add.assert_called_once()
