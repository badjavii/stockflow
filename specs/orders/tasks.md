# Tareas: Orders

Estado: Propuesta  
Referencia: `specs/orders/spec.md` y `specs/orders/plan.md`  
Responsable: Marco Girotto  

---

## T-ORD-01. Cálculo del total del pedido y líneas con snapshots

- [x] Completada

**Capa:** Dominio (`src/orders/domain/entities.py`, `src/orders/domain/exceptions.py`)

**Objetivo:** Implementar los métodos de cálculo en `OrderItem` y `Order` (`calculate_subtotal`, `calculate_tax`, `calculate_total`) basados estrictamente en los snapshots de precio unitario y tasa de impuesto, garantizando precisión `Decimal` con redondeo estándar `ROUND_HALF_UP` y validando cantidades positivas.

**Requisitos y criterios asociados:**
- RN-01 (cantidad mayor a cero), RN-06 (cálculo de total con snapshots).
- RF-07, RF-08.
- Criterios: CA-ORD-01, CA-ORD-02, CA-ORD-07, CA-ORD-08.

**Prueba que la respalda:**
- `tests/orders/domain/test_order_total_calculation.py`:
  - `test_empty_order_total_is_zero`: Total en pedido vacío es 0.00.
  - `test_order_with_multiple_items_and_tax_snapshots`: Cálculo correcto con ítems gravados y exentos.
  - `test_order_item_invalid_quantity`: Rechazo de cantidad menor o igual a cero con `InvalidQuantityError`.
  - `test_item_total_uses_historical_snapshot`: Verificación de invariabilidad ante cambios posteriores en catálogo.

**Resultado esperado:** Métodos en entidades que devuelven subtotales e impuestos calculados con exactitud de 2 decimales sin llamar a servicios externos.

**Criterio de verificación:** Ejecución exitosa de `pytest tests/orders/domain/test_order_total_calculation.py`.

**Evidencia TDD:** RED, GREEN, refactor si aplica, regresión y referencias reales. Pendiente hasta ejecutar.

---

## T-ORD-02. Transiciones de estado de confirmación en dominio (pedido vacío y ya confirmado)

- [x] Completada

**Capa:** Dominio (`src/orders/domain/entities.py`, `src/orders/domain/exceptions.py`)

**Objetivo:** Implementar la lógica del método `Order.confirm()` para validar invariantes de dominio: rechazo de confirmación si el pedido no tiene ítems y rechazo si el estado actual es distinto de `DRAFT` (ej. ya `CONFIRMED`).

**Requisitos y criterios asociados:**
- RN-02 (no confirmar pedido vacío).
- RN-05 (no confirmar pedido ya confirmado).
- RF-10.
- Criterios: CA-ORD-03, CA-ORD-04.

**Prueba que la respalda:**
- `tests/orders/domain/test_order_confirmation_domain.py`:
  - `test_confirm_empty_order_raises_empty_order_error`: Lanza `EmptyOrderError`.
  - `test_confirm_already_confirmed_order_raises_already_confirmed_error`: Lanza `AlreadyConfirmedOrderError`.
  - `test_confirm_draft_order_transitions_to_confirmed`: Transición exitosa a `OrderStatus.CONFIRMED`.

**Resultado esperado:** El método `confirm()` del agregado muta el estado a `CONFIRMED` sólo si es válido; de lo contrario, lanza excepciones de dominio sin efectos secundarios.

**Criterio de verificación:** Ejecución exitosa de `pytest tests/orders/domain/test_order_confirmation_domain.py`.

**Evidencia TDD:** RED, GREEN, refactor si aplica, regresión y referencias reales. Pendiente hasta ejecutar.

---

## T-ORD-03. Caso de uso: rechazo y compensación ante stock insuficiente o inexistente

- [x] Completada

**Capa:** Aplicación (`src/orders/application/use_cases.py`, `src/orders/application/ports/`)

**Objetivo:** Implementar en `ConfirmOrderUseCase` el flujo de validación y descuento a través de `InventoryPort`, asegurando que ante error de stock insuficiente o producto no encontrado se propague el error, no se persistan cambios en `OrderRepository` y el pedido permanezca en `DRAFT` (atomicidad todo-o-nada).

**Requisitos y criterios asociados:**
- RN-03 (no confirmar si falta stock).
- RNF-03 (confirmación atómica / rollback).
- RNF-07 (pruebas con dobles de puertos).
- Criterios: CA-ORD-06.

**Prueba que la respalda:**
- `tests/orders/application/test_confirm_order_use_case.py`:
  - `test_confirm_order_insufficient_stock_aborts_and_keeps_draft`: Double de `InventoryPort` lanza `InsufficientStockError`, verificando que `OrderRepository.save` no sea invocado y el estado continúe en `DRAFT`.
  - `test_confirm_order_product_not_found_aborts`: Double de `InventoryPort` lanza `ProductNotFoundError`.

**Resultado esperado:** Fallo controlado en la reserva que aborta el caso de uso sin modificar la persistencia de la orden.

**Criterio de verificación:** Ejecución exitosa de `pytest tests/orders/application/test_confirm_order_use_case.py -k "insufficient or product_not_found"`.

**Evidencia TDD:** RED, GREEN, refactor si aplica, regresión y referencias reales. Pendiente hasta ejecutar.

---

## T-ORD-04. Caso de uso: confirmación exitosa y descuento de existencias

- [x] Completada

**Capa:** Aplicación (`src/orders/application/use_cases.py`, `src/orders/application/ports/`)

**Objetivo:** Implementar el flujo completo exitoso de `ConfirmOrderUseCase`: verificación de existencia y propiedad del pedido (`RN-07`), invocación de `InventoryPort.deduct_stock()` con la lista de `(product_id, quantity)` (`RN-04`), cambio de estado en dominio a `CONFIRMED` y persistencia atómica mediante `OrderRepository.save()`.

**Requisitos y criterios asociados:**
- RN-04 (descontar cantidades al confirmar).
- RF-10 (confirmar pedidos propios).
- RNF-07 (comprobabilidad con dobles de puertos).
- Criterios: CA-ORD-05.

**Prueba que la respalda:**
- `tests/orders/application/test_confirm_order_use_case.py`:
  - `test_confirm_order_success_deducts_stock_and_saves`: Verifica que `InventoryPort.deduct_stock` reciba los parámetros correctos y `OrderRepository.save` reciba la orden con estado `CONFIRMED`.
  - `test_confirm_order_unauthorized_user`: Verifica que un usuario que no sea dueño del pedido reciba `UnauthorizedOrderAccessError`.

**Resultado esperado:** Orden confirmada y persistida, existencias descontadas mediante el puerto, y retorno de DTO de confirmación.

**Criterio de verificación:** Ejecución exitosa de `pytest tests/orders/application/test_confirm_order_use_case.py -k "success"`.

**Evidencia TDD:** RED, GREEN, refactor si aplica, regresión y referencias reales. Pendiente hasta ejecutar.

---

## T-ORD-06. Modelos SQLAlchemy y Mapper de persistencia

- [x] Completada

**Capa:** Infraestructura / Adaptador de salida (`app/orders/adapters/outbound/persistence/`)

**Objetivo:** Implementar modelos SQLAlchemy (`OrderModel`, `OrderItemModel`) con UUID como PK y FK, y mapper bidireccional `OrderMapper` (dominio ↔ modelo) sin lógica de negocio.

**Requisitos y criterios asociados:**
- RT-02 (PostgreSQL, UUID como PK/FK).
- RNF-06 (núcleo independiente de persistencia).
- El mapper NO valida stock, NO calcula totales, NO decide estados.

**Prueba que la respalda:**
- `tests/unit/orders/test_persistence_models.py` (17 tests):
  - PK/FK UUID en OrderModel y OrderItemModel.
  - Campos: status, timestamps, unit_price, tax_rate, quantity.
  - Relación order ↔ items.
  - Mapper preserva todos los campos (id, customer_id, status, items, timestamps).
  - Mapper NO calcula totales, NO valida stock, NO decide estados.

**Resultado esperado:** Modelos y mapper funcionales, probados en memoria sin BD real.

**Criterio de verificación:** `pytest tests/unit/orders/test_persistence_models.py` → 17 passed.

**Evidencia TDD:** RED (import falla), GREEN (modelos + mapper implementados), 17/17 PASSED.

---

## T-ORD-07. Repositorio SQLAlchemy implementando OrderRepository

- [x] Completada

**Capa:** Infraestructura / Adaptador de salida (`app/orders/adapters/outbound/persistence/repository.py`)

**Objetivo:** Implementar `SqlAlchemyOrderRepository` que cumpla el puerto `OrderRepository` usando SQLAlchemy y el mapper.

**Requisitos y criterios asociados:**
- RT-02 (persistencia PostgreSQL).
- RNF-07 (pruebas con dobles).
- Repositorio NO valida reglas de negocio, NO calcula totales.

**Prueba que la respalda:**
- `tests/unit/orders/test_persistence_repository.py` (9 tests):
  - Implementa `OrderRepository` (puerto).
  - `get_by_id`: None si no existe, Order de dominio si existe.
  - `save`: usa merge (insert/update), flush, llama a mapper.
  - Repositorio no valida stock ni calcula totales.
  - Round-trip dominio → modelo → dominio preserva datos.

**Resultado esperado:** Repositorio funcional probado con mock de Session.

**Criterio de verificación:** `pytest tests/unit/orders/test_persistence_repository.py` → 9 passed.

**Evidencia TDD:** RED (import falla), GREEN (repositorio implementado), 9/9 PASSED.

---

## T-ORD-05. Adaptador HTTP FastAPI para confirmación de pedido

- [x] Completada

**Capa:** Adaptador de entrada (`app/orders/adapters/inbound/http/router.py`, `schemas.py`)

**Objetivo:** Exponer el endpoint `POST /orders/{id}/confirm` en FastAPI, inyectando el caso de uso `ConfirmOrderUseCase` con los adaptadores correspondientes, obteniendo el usuario autenticado desde el contexto/dependencia de identidad y mapeando las excepciones de dominio a códigos de estado HTTP coherentes.

**Requisitos y criterios asociados:**
- RF-10 (confirmar pedido vía HTTP).
- RT-01 (FastAPI como adaptador HTTP).
- RNF-10 (contratos HTTP y códigos coherentes: 200 para éxito, 400 para pedido vacío/ya confirmado, 404 para no encontrado, 409 o 422 para stock insuficiente, 403 para no autorizado).
- Criterios: CA-ORD-03, CA-ORD-04, CA-ORD-05, CA-ORD-06.

**Prueba que la respalda:**
- `tests/unit/orders/adapters/test_orders_router.py` (19 tests):
  - `test_post_create_order_201_created`: Crear pedido en DRAFT.
  - `test_post_create_order_returns_order_with_id`: Pedido creado con UUID.
  - `test_post_add_item_200_ok`: Agregar ítem válido.
  - `test_post_add_item_400_invalid_quantity`: Cantidad 0 → 400.
  - `test_post_add_item_400_negative_quantity`: Cantidad negativa → 400.
  - `test_post_add_item_409_confirmed_order`: Pedido confirmado → 409.
  - `test_post_add_item_422_insufficient_stock`: Sin stock → 422.
  - `test_post_add_item_403_unauthorized`: Usuario no dueño → 403.
  - `test_get_order_200_ok`: Consultar pedido propio.
  - `test_get_order_404_not_found`: Pedido inexistente → 404.
  - `test_get_order_403_unauthorized`: Usuario no dueño → 403.
  - `test_list_orders_200_ok`: Listar pedidos propios.
  - `test_list_orders_200_empty`: Sin pedidos → lista vacía.
  - `test_post_confirm_order_200_ok`: Confirmación exitosa.
  - `test_post_confirm_order_400_empty_order`: Mapeo de EmptyOrderError → 400.
  - `test_post_confirm_order_404_not_found`: Mapeo de OrderNotFoundError → 404.
  - `test_post_confirm_order_409_already_confirmed`: Mapeo de AlreadyConfirmedOrderError → 409.
  - `test_post_confirm_order_422_insufficient_stock`: Mapeo de InsufficientStockError → 422.
  - `test_post_confirm_order_403_forbidden`: Mapeo de UnauthorizedOrderAccessError → 403.

**Resultado esperado:** Endpoints HTTP funcionales que cumplen con los contratos de API y delegan la ejecución a los casos de uso.

**Criterio de verificación:** `pytest tests/unit/orders/adapters/test_orders_router.py` → 19 passed.

**Evidencia TDD:** RED (router.py no existía), GREEN (implementado mínimamente), 19/19 tests PASSED.

---

## T-ORD-08. Caso de uso: creación de pedido en DRAFT

- [x] Completada

**Capa:** Aplicación (`app/orders/application/use_cases.py`)

**Objetivo:** Implementar `CreateOrderUseCase` para crear un nuevo pedido en estado DRAFT para el cliente autenticado, generando UUID y timestamps.

**Requisitos y criterios asociados:**
- RF-07 (crear pedido).
- RN-01 (cantidad > 0 - validado al agregar ítems).

**Prueba que la respalda:**
- `tests/unit/orders/test_create_order_use_case.py` (6 tests):
  - `test_create_order_generates_uuid`: UUID único generado.
  - `test_create_order_sets_draft_status`: Estado inicial DRAFT.
  - `test_create_order_has_empty_items`: Lista de items vacía.
  - `test_create_order_sets_customer_id`: customer_id asignado.
  - `test_create_order_sets_timestamps`: created_at y updated_at.
  - `test_create_order_is_saved`: Persistido en repositorio.

**Resultado esperado:** Caso de uso funcional que crea pedidos en DRAFT.

**Criterio de verificación:** `pytest tests/unit/orders/test_create_order_use_case.py` → 6 passed.

**Evidencia TDD:** RED (import falla), GREEN (implementado), 6/6 PASSED.

---

## T-ORD-09. Caso de uso: agregar ítem a pedido

- [x] Completada

**Capa:** Aplicación (`app/orders/application/use_cases.py`, `app/orders/domain/entities.py`)

**Objetivo:** Implementar `AddItemToOrderUseCase` para agregar ítems a pedidos en DRAFT, validando cantidad > 0 (RN-01), snapshot de precio y tax_rate, y autorización (RN-07). Incluye `Order.add_item()` en dominio.

**Requisitos y criterios asociados:**
- RF-08 (agregar ítems).
- RN-01 (cantidad > 0), RN-07 (propiedad).
- Snapshot de unit_price y tax_rate en OrderItem.

**Prueba que la respalda:**
- `tests/unit/orders/test_add_item_use_case.py` (6 tests):
  - `test_add_item_creates_item_with_valid_quantity`: Ítem creado correctamente.
  - `test_add_item_rejects_zero_quantity`: Cantidad 0 → InvalidQuantityError.
  - `test_add_item_rejects_negative_quantity`: Cantidad negativa → InvalidQuantityError.
  - `test_add_item_to_confirmed_order_raises_error`: Pedido confirmado → AlreadyConfirmedOrderError.
  - `test_add_item_price_snapshot_not_recalculated`: Snapshots preservados.
  - `test_add_item_increments_existing_item`: Mismo producto incrementa cantidad.

**Resultado esperado:** Caso de uso funcional con validaciones de dominio.

**Criterio de verificación:** `pytest tests/unit/orders/test_add_item_use_case.py` → 6 passed.

**Evidencia TDD:** RED (import falla), GREEN (implementado), 6/6 PASSED.

---

## T-ORD-10. Caso de uso: consultar pedido propio

- [x] Completada

**Capa:** Aplicación (`app/orders/application/use_cases.py`)

**Objetivo:** Implementar `GetOrderUseCase` para consultar un pedido propio (RN-07), validando autorización.

**Requisitos y criterios asociados:**
- RF-09 (consultar pedido).
- RN-07 (verificación de propiedad).

**Prueba que la respalda:**
- `tests/unit/orders/test_get_order_use_case.py` (3 tests):
  - `test_get_order_returns_order`: Retorna pedido existente.
  - `test_get_order_not_found_raises_error`: Pedido inexistente → OrderNotFoundError.
  - `test_get_order_unauthorized_raises_error`: Usuario no dueño → UnauthorizedOrderAccessError.

**Resultado esperado:** Caso de uso funcional con autorización.

**Criterio de verificación:** `pytest tests/unit/orders/test_get_order_use_case.py` → 3 passed.

**Evidencia TDD:** RED (import falla), GREEN (implementado), 3/3 PASSED.

---

## T-ORD-11. Caso de uso: listar pedidos propios

- [x] Completada

**Capa:** Aplicación (`app/orders/application/use_cases.py`, `app/orders/application/ports/order_repository.py`, `app/orders/adapters/outbound/persistence/repository.py`)

**Objetivo:** Implementar `ListOrdersUseCase` para listar pedidos del cliente autenticado (RN-07). Incluye `list_by_customer` en el puerto y repositorio.

**Requisitos y criterios asociados:**
- RF-09 (listar pedidos).
- RN-07 (solo pedidos propios).

**Prueba que la respalda:**
- `tests/unit/orders/test_list_orders_use_case.py` (3 tests):
  - `test_list_orders_returns_only_own_orders`: Solo pedidos del usuario.
  - `test_list_orders_empty_when_no_orders`: Lista vacía si no hay pedidos.
  - `test_list_orders_preserves_order_statuses`: Estados preservados.

**Resultado esperado:** Caso de uso funcional con filtro por cliente.

**Criterio de verificación:** `pytest tests/unit/orders/test_list_orders_use_case.py` → 3 passed.

**Evidencia TDD:** RED (import falla), GREEN (implementado), 3/3 PASSED.

---

## T-ORD-12. Endpoints HTTP: POST /orders, POST /orders/{id}/items, GET /orders/{id}, GET /orders

- [x] Completada

**Capa:** Adaptador de entrada (`app/orders/adapters/inbound/http/router.py`, `schemas.py`)

**Objetivo:** Exponer los endpoints CRUD de pedidos en FastAPI con mapeo de excepciones a códigos HTTP.

**Requisitos y criterios asociados:**
- RF-07, RF-08, RF-09, RF-10.
- RN-01 (cantidad > 0), RN-07 (propiedad).
- RT-01 (FastAPI), RNF-10 (códigos HTTP).

**Prueba que la respalda:**
- `tests/unit/orders/adapters/test_orders_router.py` (19 tests): ver lista en T-ORD-05.

**Resultado esperado:** Endpoints HTTP funcionales.

**Criterio de verificación:** `pytest tests/unit/orders/adapters/test_orders_router.py` → 19 passed.

**Evidencia TDD:** RED (tests fallan), GREEN (endpoints implementados), 19/19 PASSED.
