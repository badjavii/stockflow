# Tareas: Integración funcional — T-INT-01

Descomposición concisa de **T-INT-01 (autenticación real e infraestructura compartida)** conforme a [spec.md](spec.md) y [plan.md](plan.md) aprobados. Las tareas `T-INT-02` a `T-INT-05` quedan fuera de este ciclo.

---

## T-INT-01-A. Repetibilidad de persistencia de catálogo (`test_catalog_lifecycle`)

- [x] Completada

**Objetivo:** Aislar `ProductRepositoryTests.test_catalog_lifecycle` en [tests/integration/inventory/test_product_repository.py](../../tests/integration/inventory/test_product_repository.py) dentro de un esquema temporal PostgreSQL dedicado (`inv_lifecycle_<uuid>`) con limpieza en `addCleanup`, evitando residuos en `public` y permitiendo ejecuciones repetidas sin recrear `inventory_test`.

**Requisitos y criterios asociados:** `RNF-04`, `RNF-05`, `CA-INT-11`.

**Resultado esperado:** `test_catalog_lifecycle` verifica `upgrade("head")` → `downgrade("508bfd71d702")` → `upgrade("head")` → `check()`, persistencia y restricciones `CHECK`, dejando limpia la base `inventory_test` tras su ejecución.

**Criterio de verificación:** Dos corridas consecutivas de `tests/integration/inventory/` sobre la misma base `inventory_test` sin `DROP DATABASE` pasan íntegramente.

**Evidencia TDD:**
- **RED:** dos ejecuciones consecutivas de `INVENTORY_TEST_URL=... .venv/bin/python -m pytest tests/integration/inventory/test_product_repository.py -v` fallaron en la segunda pasada (`1 failed, 5 warnings in 0.17s`) por tablas residuales en `public` (`['alembic_version', 'orders', 'order_items', 'users', 'products'] != []`).
- **GREEN:** se aisló `test_catalog_lifecycle` en esquema temporal `inv_lifecycle_<uuid>` mediante `CreateSchema`, `-csearch_path={schema}` y `DropSchema(schema, cascade=True)` en `addCleanup`; dos corridas consecutivas pasaron (`1 passed, 5 warnings in 0.48s` y `1 passed, 5 warnings in 0.46s`).

---

## T-INT-01-B. Migración de pruebas HTTP unitarias e integradas hacia Identity real

- [x] Completada

**Objetivo:** Actualizar [tests/unit/inventory/test_products_http.py](../../tests/unit/inventory/test_products_http.py) para sustituir overrides de `get_verifier` por `get_current_user` / `require_admin`, y migrar [tests/integration/inventory/conftest.py](../../tests/integration/inventory/conftest.py), [test_products.py](../../tests/integration/inventory/test_products.py), [test_order_items.py](../../tests/integration/inventory/test_order_items.py), [test_confirmation.py](../../tests/integration/inventory/test_confirmation.py) y [test_concurrency.py](../../tests/integration/inventory/test_concurrency.py) a `create_app()`, `get_session_factory` en esquema aislado, usuarios reales en `users`, JWT emitidos por `POST /auth/token` y cobertura completa de `CA-INT-01` a `CA-INT-11`.

**Requisitos y criterios asociados:** `RF-03`, `RF-04`, `RF-05`, `RF-06`, `RF-08`, `RF-10`, `RF-INT-07`, `RNF-02`, `RNF-03`, `RNF-04`, `RNF-07`, `RNF-09`, `RNF-10`, `RN-07`, `RN-08`, `RN-ID-06`, `RN-ID-07` · `CA-INT-01` a `CA-INT-11`.

**Resultado esperado:** Ninguna prueba de integración HTTP sustituye el verificador de autenticación ni usa JWT sintéticos desconectados de `users`; se prueban expiración determinista por reloj, usuario eliminado sin FK, cuenta inactiva, cambio de rol, suplantación, pedido ajeno, atomicidad, concurrencia e infraestructura compartida (`Engine`, sesiones aisladas y `dispose()`).

**Criterio de verificación:** Ejecución RED antes de conectar `Inventory` y `items.py`, seguida de ejecución GREEN en PostgreSQL 17 aislado.

**Evidencia TDD:**
- **RED:** antes de conectar `Inventory` e `items.py`, `.venv/bin/python -m pytest tests/unit/inventory/test_products_http.py -v` falló (`1 failed, 1 passed, 5 warnings in 0.71s`) y `INVENTORY_TEST_URL=... .venv/bin/python -m pytest tests/integration/inventory/test_products.py tests/integration/inventory/test_order_items.py tests/integration/inventory/test_confirmation.py -v` falló (`6 failed, 2 passed, 5 warnings, 6 errors in 6.37s`) al rechazar `get_verifier` los JWT reales emitidos por `/auth/token`.
- **GREEN:** tras completar `T-INT-01-C`, `.venv/bin/python -m pytest tests/unit/inventory/test_products_http.py -v` pasó (`2 passed, 5 warnings in 0.88s`) y `tests/integration/inventory/` pasó íntegramente sobre PostgreSQL 17 (`19 passed, 9 warnings in 11.10s`).

---

## T-INT-01-C. Conexión de Inventory y escrituras de Orders con Identity y `session_scope` compartido

- [x] Completada

**Objetivo:** Conectar [app/orders/adapters/inbound/http/items.py](../../app/orders/adapters/inbound/http/items.py) a `require_customer` (extrayendo `AuthenticatedUser.user_id`) y `get_session_factory` + `session_scope`; y conectar [app/inventory/adapters/inbound/http/router.py](../../app/inventory/adapters/inbound/http/router.py) a `require_admin` (`POST /products`), `get_current_user` (`GET /products`, `GET /products/{product_id}`) y `get_session_factory` + `session_scope`, eliminando `get_verifier`, `Verifier`, `current_actor`, `bearer` duplicado y `get_engine()`.

**Requisitos y criterios asociados:** `RF-INT-01` a `RF-INT-06`, `RNF-02`, `RNF-03`, `RNF-04`, `RNF-06`, `RNF-09`, `RNF-10`, `RN-07`, `RN-08`, `RN-ID-06`, `RN-ID-07`, `RT-01` a `RT-04` · `CA-INT-01` a `CA-INT-09`, `CA-INT-12`.

**Resultado esperado:** Todos los endpoints activos de `Inventory` y `items_router` comparten un único `Engine` en `app.state`, confirman la transacción en `scope="function"` antes de responder éxito HTTP, revierten ante fallos controlados y mantienen separados los núcleos hexagonales y las sesiones de lectura de identidad frente a escritura.

**Criterio de verificación:** Todas las pruebas migradas en `T-INT-01-B` y `tests/unit/inventory/test_products_http.py` pasan en GREEN sin referencias restantes a mecanismos provisionales en `Inventory` ni `items.py`.

**Evidencia TDD:**
- **GREEN:** `items.py` conectado a `require_customer` y `get_session_factory` + `session_scope`; `inventory/router.py` conectado a `require_admin`, `get_current_user` y `get_session_factory` + `session_scope`. `rg -n "get_verifier|current_actor|get_engine" app/ tests/` sin coincidencias (`Clean: no provisional hooks left`). Validado junto a `test_shared_engine_lifecycle_and_session_isolation_across_modules` y `test_concurrency.py` dentro de `tests/integration/inventory/` (`19 passed`).

---

## T-INT-01-D. Verificación integral, repetibilidad y cierre documental

- [x] Completada

**Objetivo:** Verificar compilación Python, independencia de núcleos (`CA-INT-12`), ausencia de regresiones en `Identity` y `Orders`, dos ejecuciones consecutivas de `tests/integration/inventory/` sin recrear `inventory_test` y regresión completa sobre PostgreSQL 17 aislado; cerrar `T-INV-14` si se demuestra cumplimiento y actualizar `tasks.md`, `memory.md` y `docs/prompts/identity.md` (`ID-020`).

**Requisitos y criterios asociados:** `CA-INT-01` a `CA-INT-12`, `T-INV-14`.

**Resultado esperado:** Suite completa aprobada en PostgreSQL 17 aislado y en modo unitario sin BD, repetibilidad comprobada sin `DROP DATABASE` entre corridas y trazabilidad documental actualizada.

**Criterio de verificación:** Comandos y conteos reales de `compileall`, `pytest` en doble corrida de `Inventory`, `pytest` combinado con PostgreSQL 17 y `pytest` sin PostgreSQL.

**Evidencia TDD:**
- **Independencia hexagonal (`CA-INT-12`):** `rg -n "(fastapi|sqlalchemy|jwt|pwdlib)" app/identity/domain/ app/identity/application/ app/inventory/domain/ app/inventory/application/ app/orders/domain/ app/orders/application/` sin coincidencias.
- **Compilación:** `.venv/bin/python -m compileall -q app tests alembic` con salida `0`.
- **Repetibilidad sin recrear `inventory_test`:** corrida 1 `19 passed, 9 warnings in 11.10s`; corrida 2 consecutiva `19 passed, 9 warnings in 10.66s`.
- **Regresión completa sobre PostgreSQL 17 aislado:** `TEST_DATABASE_URL=... TEST_DATABASE_ISOLATED=1 TEST_DATABASE_MARKER="t-int-01-verify-2026" INVENTORY_TEST_URL=... .venv/bin/python -m pytest -v` → `329 passed, 11 warnings, 19 subtests passed in 17.44s`.
- **Modo unitario sin PostgreSQL:** `.venv/bin/python -m pytest tests/unit/ -v` → `278 passed, 7 warnings, 19 subtests passed in 2.58s`; `.venv/bin/python -m pytest -v` → `279 passed, 50 skipped, 7 warnings, 19 subtests passed in 3.07s`.
- **Cierre SDD:** marcada `T-INV-14` como completada en [specs/inventory/RN-08/task.md](../inventory/RN-08/task.md) y [specs/inventory/README.md](../inventory/README.md).

---

## T-INT-02. Completar rutas, autorización por perfil y respuestas de Orders

- [x] Completada

**Objetivo:** Publicar `POST /orders`, `GET /orders` y `GET /orders/{order_id}` en un único router consolidado de `Orders` conectado a `Identity` real e infraestructura compartida, eliminando mocks e identidades fijas de producción e incorporando `total` en `OrderResponse`.

**Requisitos y criterios asociados:** `RF-07`, `RF-09`, `RN-07`, `RN-ID-07`, `RF-INT-08` a `RF-INT-10` · `CA-INT-13`, `CA-INT-14`, `CA-INT-15`.

**Resultado esperado:** `CUSTOMER` crea y consulta solo sus pedidos (`201`/`200`, `403` en ajenos); `ADMIN` consulta todos los pedidos del sistema sin poder crear/modificar/confirmar; `app/orders/` queda libre de dobles simulados y rutas duplicadas.

**Criterio de verificación:** Pruebas unitarias de `Orders` (incluyendo casos `ADMIN` global) y pruebas HTTP integradas en PostgreSQL 17 en RED → GREEN.

**Evidencia TDD:**
- **RED:** `test_get_order_use_case.py` y `test_list_orders_use_case.py` fallaron (`2 failed, 6 passed in 0.06s`); integración HTTP en `test_orders_e2e.py` falló (`1 failed`, `404 == 401`) al no estar publicadas aún las rutas consolidadas.
- **GREEN:** consolidado único `router` (`/orders`) en `app/orders/adapters/inbound/http/router.py` montado en `app/main.py`, añadido `list_all()` en `OrderRepository` y `SqlAlchemyOrderRepository`, añadido parámetro `is_admin` en `GetOrderUseCase` y `ListOrdersUseCase`, eliminados `items_router`, `get_current_user_id` y `app/orders/adapters/outbound/inventory/in_memory_stock.py` (doble movido a `tests/unit/orders/fakes.py`). `tests/unit/orders/`: `84 passed, 5 warnings in 0.84s`; `test_orders_crud_and_role_permissions_integration`: `1 passed, 5 warnings in 0.80s`.

---

## T-INT-03. Precios autoritativos desde catálogo, cantidades acumuladas y `RN-06`

- [x] Completada

**Objetivo:** Obtener `unit_price` desde `products` vía `InventoryPort`, eliminar `unit_price` y `tax_rate` de `AddItemRequest`, aplicar `RN-06` sin impuestos adicionales, conservar el precio histórico de línea al incrementar unidades, validar demanda acumulada en `DRAFT` y validar rangos monetarios y enteros compatibles con PostgreSQL.

**Requisitos y criterios asociados:** `RF-08`, `RN-01`, `RN-03`, `RN-06`, `RF-INT-11` a `RF-INT-13`, `RNF-10` · `CA-INT-16`, `CA-INT-17`, `CA-INT-18`, `CA-INT-19`.

**Resultado esperado:** Manipulación de precios rechazada con `422`, totales calculados exactamente como suma `unit_price * quantity` en `Decimal`, snapshot preservado tras cambios en catálogo y validación de stock acumulado antes de descontar solo al confirmar.

**Criterio de verificación:** Pruebas unitarias y HTTP integradas RED → GREEN cubriendo precios, acumulación, límites PostgreSQL y conservación de snapshots.

**Evidencia TDD:**
- **RED:** suite unitaria de contratos de precios, acumulación, validación y `RN-06` sin impuestos adicionales (`18 failed, 22 passed, 5 warnings, 4 subtests passed in 1.14s`).
- **GREEN:** `StockReader.get_price`, `AvailabilityService.get_unit_price`, `InventoryPort.get_unit_price`, cálculo `RN-06` en `OrderItem.calculate_total()` (`Decimal`, `ROUND_HALF_UP`, sin impuestos adicionales), validación acumulada en `AddItemToOrderUseCase`, `AddItemRequest` con `ConfigDict(extra="forbid")` solo con `product_id` y `quantity` (`ge=-2_147_483_648, le=2_147_483_647`) y validación positiva/INT4 en `Inventory`. También se corrigió `test_shared_engine_lifecycle_and_session_isolation_across_modules` conservando referencias vivas en `created_sessions`. `tests/unit/orders/ tests/unit/inventory/`: `112 passed, 1 warning, 25 subtests passed in 1.13s`; subconjunto de integración: `15 passed, 1 warning in 8.74s`.

---

## T-INT-04. Integridad referencial, timestamps UTC, estandarización HTTP y E2E

- [x] Completada

**Objetivo:** Añadir migración Alembic posterior a `265d677ad43e` con detección no destructiva de huérfanos, FK `order_items.product_id -> products.id` y restricciones `CHECK`; unificar timestamps UTC en `Orders`; estandarizar errores `RNF-10`; conservar referencias vivas de sesiones en pruebas de `Engine` compartido; adaptar pruebas de producto inexistente a la FK sin perder atomicidad; y añadir flujo E2E completo exclusivamente vía API real.

**Requisitos y criterios asociados:** `RT-02`, `RNF-03`, `RNF-04`, `RNF-09`, `RNF-10`, `RNF-INT-02` a `RNF-INT-04` · `CA-INT-20`, `CA-INT-21`, `CA-INT-22`.

**Resultado esperado:** `alembic heads`, `upgrade`, `downgrade` y `check` limpios, detección verificada de huérfanos, timestamps UTC coherentes, matriz completa de autenticación inválida en todas las rutas y regresión completa + doble corrida de repetibilidad en PostgreSQL 17.

**Criterio de verificación:** Ejecución RED → GREEN de cada bloque, `compileall`, doble corrida de `Inventory` sin recrear BD y regresión total en PostgreSQL 17 aislado.

**Evidencia TDD:**
- **RED:** `test_create_order_use_case.py` falló (`1 failed, 5 passed`) por timestamps sin zona horaria y subconjunto de integración falló (`3 failed, 7 passed`) por migración ausente, falta de FK y `created_at` naive.
- **GREEN:** nueva migración `alembic/versions/ece841d6ab2e_add_orders_products_integrity_.py` (`down_revision = "265d677ad43e"`) con detección no destructiva de huérfanos (`RuntimeError`), pre-checks y restricciones `fk_order_items_product_id_products`, `ck_orders_status`, `ck_order_items_quantity_positive`, `ck_order_items_unit_price_positive` y `ck_products_price_positive`; timestamps UTC conscientes en dominio/persistencia de `Orders`; `error_handlers.py` ampliado con nombres de campo seguros no sensibles; prueba E2E completa y matriz de autenticación inválida en `test_orders_e2e.py`, prueba de migración/huérfanos en `test_product_repository.py` y prueba FK+atomicidad en `test_confirmation.py`.
- **Verificación final:** `alembic heads` (`ece841d6ab2e (head)`), `alembic upgrade head` y `alembic check` (`No new upgrade operations detected.`); `.venv/bin/python -m compileall -q app tests alembic`; búsqueda limpia sin símbolos provisionales en `app/` ni dependencias de framework/ORM en `domain/` y `application/`; doble corrida consecutiva de `tests/integration/inventory/ -v` sin recrear `inventory_test` (`21 passed, 1 warning in 12.14s` y `21 passed, 1 warning in 13.64s`); suite completa en PostgreSQL 17 aislado (`337 passed, 1 warning, 25 subtests passed in 18.47s`); `.venv/bin/python -m pytest tests/unit/ -v` (`284 passed, 1 warning, 25 subtests passed in 2.65s`); `.venv/bin/python -m pytest -v` sin PostgreSQL externo (`285 passed, 52 skipped, 1 warning, 25 subtests passed in 2.54s`).

---

## T-INT-05. Auditoría final, Docker Compose aislado, CI (`INC-CI-01`) y cierre

- [x] Completada

**Objetivo:** Ejecutar correcciones finales de auditoría (suma de duplicados históricos, precios finitos/representables en `Numeric(12, 2)` bloqueando `NaN` en dominio y PostgreSQL, encabezado de `app/main.py` y limpieza de `docker-compose.yml`), validar el despliegue completo con Docker Compose aislado sin montajes ni servicios externos de IA, corregir el checkout en `.github/workflows/tests.yml` (manteniendo `INC-CI-01` pendiente de ejecución remota), ejecutar regresión completa sobre PostgreSQL 17 aislado y actualizar la documentación de entrega.

**Requisitos y criterios asociados:** `RF-01` a `RF-10`, `RN-01` a `RN-08`, `RNF-01` a `RNF-10`, `RT-01` a `RT-07` · `CA-INT-23`, `CA-INT-24`.

**Resultado esperado:** Suite unitaria y de integración PostgreSQL 17 en verde incluyendo pruebas directas de `NaN`/`Infinity`/`CHECK` y FK, Docker Compose validado pre/post reinicio y ante configuraciones inválidas, workflow YAML válido y documentación de entrega coherente sin secretos ni mocks productivos.

**Criterio de verificación:** Evidencia RED → GREEN de auditoría, `alembic heads`/`upgrade`/`check`, `compileall`, doble corrida de `Inventory`, suite completa en PostgreSQL 17, prueba de checkout local con formato `sha256` y ciclo Docker Compose completo.

**Evidencia TDD y verificación:**
- **RED:** unitarias (`13 failed, 18 passed, 1 warning, 15 subtests passed in 1.00s` por suma de líneas duplicadas y precios inválidos/desbordados) e integración en PostgreSQL 17 (`test_product_repository.py`: `4 failed, 1 passed, 1 deselected, 1 warning, 4 subtests passed in 0.74s` al comprobar que `'NaN'::numeric` y `'Infinity'` no quedaban bloqueados uniformemente como esperaba la prueba).
- **GREEN:** `AddItemToOrderUseCase` suma todas las líneas coincidentes; `Product` y `OrderItem` exigen `Decimal` finito, positivo y exacto en `Numeric(12, 2)`; `ck_products_price_positive`, `ck_order_items_unit_price_positive` y `ece841d6ab2e` bloquean `'NaN'::numeric` y valores `<= 0` o `> 9999999999.99`; unitarias pasaron (`28 passed, 1 warning, 18 subtests passed in 0.87s`) e integración de migraciones/CHECKs pasó (`2 passed, 1 warning, 10 subtests passed in 0.69s`).
- **CI (`INC-CI-01`):** `.github/workflows/tests.yml` actualizado para detectar repositorios `sha256` (`git init --object-format=sha256` cuando `EXPECTED_SHA` tiene 64 caracteres), descargar referencias existentes y validar `HEAD == EXPECTED_SHA`; validado con YAML + `bash -n` + simulación local contra `b2f1afb6...` (pendiente de ejecución remota tras push autorizado).
- **Docker Compose (`stockflow-final-verify`, `Mounts == []`, sin servicios de IA):** build e inicio saludable de PostgreSQL 17 y API, `alembic upgrade head` (`ece841d6ab2e`), `bootstrap_cli`, `/health`, `/docs`, `/openapi.json`, flujo HTTP completo (`register`, `token`, `products`, `orders`, `items`, `confirm`), persistencia e idempotencia tras `restart db api`, `295 passed, 2 warnings, 30 subtests passed in 3.57s` dentro del contenedor, logs sin secretos, rechazo seguro (salida `1`) ante `ADMIN_PASSWORD="too-short"` y `JWT_SECRET_KEY="too-short-jwt-key"`, y limpieza exclusiva de recursos temporales.
- **Regresión y auditoría final:** `alembic heads` (`ece841d6ab2e (head)`), `alembic upgrade head`, `alembic check` (`No new upgrade operations detected.`); `.venv/bin/python -m compileall -q app tests alembic` en `0`; búsqueda limpia sin símbolos provisionales ni dependencias prohibidas en núcleos hexagonales; doble corrida consecutiva de `tests/integration/inventory/ -v` (`21 passed, 1 warning, 10 subtests passed in 12.34s` y `21 passed, 1 warning, 10 subtests passed in 12.62s`); suite completa en PostgreSQL 17 aislado (`348 passed, 1 warning, 40 subtests passed in 19.21s`); `.venv/bin/python -m pytest tests/unit/ -v` (`295 passed, 2 warnings, 30 subtests passed`); `.venv/bin/python -m pytest -v` sin PostgreSQL (`296 passed, 52 skipped, 1 warning, 30 subtests passed in 2.95s`).
