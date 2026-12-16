# ============================================================
"""
@file tests/integration/inventory/test_concurrency.py
@author Gustavo Morales
@brief Verifica la serialización de escrituras de pedidos y saldos.
@details Sincroniza conexiones PostgreSQL independientes antes del bloqueo.
@see specs/inventory/RF-06/task.md
"""
# ============================================================

from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from app.orders.adapters.outbound.persistence.repository import SqlAlchemyOrderRepository


# ============================================================
def read_purchase(engine, order_id):
    """
    @brief Recupera el estado persistido en una sesión nueva.
    @details Incluye los valores históricos para contrastar el total después de reiniciar.
    @param engine Motor del esquema de pruebas.
    @param order_id Pedido existente.
    @return Estado, líneas, total y saldos de los productos del pedido.
    """
    with Session(engine) as session:
        order = SqlAlchemyOrderRepository(session).get_by_id(order_id)
        balances = session.execute(text(
            "SELECT DISTINCT p.id, p.stock FROM products p "
            "JOIN order_items i ON i.product_id = p.id WHERE i.order_id = :id"
        ), {"id": order_id})
        return {
            "status": order.status.value,
            "items": sorted([str(i.id), str(i.product_id), i.quantity,
                             str(i.unit_price), str(i.tax_rate)] for i in order.items),
            "total": str(order.calculate_total()),
            "stock": {str(product): stock for product, stock in balances},
        }


def race(database, catalog, owner, requests):
    """
    @brief Inicia ambas solicitudes en sesiones diferentes.
    @details La barrera exige dos conexiones activas antes de ejecutar SELECT FOR UPDATE.
    @param database Motor aislado de PostgreSQL.
    @param catalog Fábrica de clientes con JWT firmado.
    @param owner Propietario de los pedidos.
    @param requests Dos pares de ruta y cuerpo.
    @return Códigos HTTP en el orden de entrada.
    """
    barrier = Barrier(2, timeout=10)
    sessions = set()

    def synchronize(conn, cursor, statement, parameters, context, executemany):
        """@brief Espera a la segunda transacción antes de bloquear el pedido."""
        if "FROM orders " in statement.replace("\n", " ") and "FOR UPDATE" in statement:
            cursor.execute("SET LOCAL lock_timeout = '5s'")
            sessions.add(conn.connection.driver_connection.info.backend_pid)
            barrier.wait()

    def send(request):
        """@brief Ejecuta una petición con su propio cliente."""
        url, body = request
        with catalog("CUSTOMER", owner) as client:
            return client.post(url, json=body).status_code

    event.listen(database, "before_cursor_execute", synchronize)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(send, requests))
        assert len(sessions) == 2
        return results
    finally:
        event.remove(database, "before_cursor_execute", synchronize)


# ============================================================
@pytest.mark.parametrize("scenario", ["last_unit", "same_order", "add_item"])
def test_concurrent_writes(database, draft, catalog, scenario):
    """
    @brief Verifica ausencia de sobreventa, doble descuento y escrituras tardías.
    @details El alta concurrente se incluye en el total o se rechaza por estado.
    """
    owner, first = draft
    second = first
    stock = 2 if scenario == "add_item" else 1
    if scenario == "last_unit":
        second = uuid4()
        with database.begin() as conn:
            conn.execute(text("INSERT INTO orders(id,customer_id) VALUES (:id,:owner)"),
                         {"id": second, "owner": owner})

    with catalog("ADMIN", uuid4()) as admin:
        response = admin.post("/products", json={"name": "Caja", "price": "2.50", "stock": stock})
        assert response.status_code == 201
        product = response.json()["id"]
    item = {"product_id": product, "quantity": 1, "unit_price": "2.50", "tax_rate": "0.10"}
    with catalog("CUSTOMER", owner) as client:
        for order in {first, second}:
            assert client.post(f"/orders/{order}/items", json=item).status_code == 200

    other = (f"/orders/{second}/confirm", None)
    if scenario == "add_item":
        other = (f"/orders/{first}/items", item)
    results = race(database, catalog, owner, [(f"/orders/{first}/confirm", None), other])
    if scenario == "last_unit":
        assert sorted(results) == [200, 422]
    elif scenario == "same_order":
        assert sorted(results) == [200, 409]
    else:
        assert results in ([200, 200], [200, 409])

    database.dispose()
    quantity = 2 if results == [200, 200] else 1
    for order, status in zip((first, second), results):
        saved = read_purchase(database, order)
        assert saved["status"] == ("DRAFT" if status == 422 else "CONFIRMED")
        line, = saved["items"]
        assert line[1:] == [product, quantity, "2.50", "0.1000"]
        assert Decimal(saved["total"]) == Decimal("2.75") * quantity
        assert saved["stock"] == {product: stock - quantity}
