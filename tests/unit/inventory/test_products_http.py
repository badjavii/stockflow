# ============================================================
"""
@file tests/unit/inventory/test_products_http.py
@author Gustavo Morales
@brief Comprueba el contrato HTTP de productos.
@details Simula Identity y persistencia mediante dependencias de FastAPI.
@see specs/inventory/RN-08/task.md
"""
# ============================================================

from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock
from uuid import uuid4

from fastapi.testclient import TestClient
from app.main import app


class ProductHttpTests(TestCase):
    """
    @brief Valida permisos y respuestas de las rutas registradas.
    @details Los tokens de prueba representan decisiones del verificador.
    """

    def test_default_denies_access(self):
        """@brief Ninguna ruta acepta credenciales sin Identity."""
        with TestClient(app) as client:
            for path in ("/products", f"/products/{uuid4()}"):
                for headers in ({}, {"Authorization": "Bearer untrusted"}):
                    response = client.get(path, headers=headers)
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.headers["www-authenticate"], "Bearer")
                    self.assertNotIn("untrusted", response.text)

    def test_catalog_permissions(self):
        """@brief Verifica alta, consulta y rechazos sin escritura adicional."""
        from app.inventory.adapters.inbound.http.router import get_repository, get_verifier

        repo = Mock()
        actors = {role: SimpleNamespace(user_id=uuid4(), role=role)
                  for role in ("CUSTOMER", "ADMIN")}
        original = app.dependency_overrides.copy()
        self.addCleanup(setattr, app, "dependency_overrides", original)
        app.dependency_overrides[get_verifier] = lambda: actors.get
        app.dependency_overrides[get_repository] = lambda: repo
        data = {"name": "Caja", "stock": 0, "price": "3.50"}
        with TestClient(app) as client:
            for token in ("invalid", "expired"):
                client.headers["Authorization"] = f"Bearer {token}"
                denied = client.post("/products", json=data)
                self.assertEqual(denied.status_code, 401)
                self.assertEqual(denied.headers["www-authenticate"], "Bearer")
                self.assertNotIn(token, denied.text)
            client.headers["Authorization"] = "Bearer CUSTOMER"
            self.assertEqual(client.post("/products", json={**data, "role": "ADMIN"}).status_code, 403)
            client.headers["Authorization"] = "Bearer ADMIN"
            for stock in (-1, True, 1.5):
                self.assertEqual(client.post("/products", json={**data, "stock": stock}).status_code, 422)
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
