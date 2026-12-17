# Plan de implementación: Integración funcional (T-INT-01)

Estado: aprobada. Basado en [spec.md](spec.md) aprobada (`ID-018` / revisión `ID-019`). Responsable: Javier Otero (coordinación técnica e integración, con participación de Gustavo Morales y Marco Girotto).

## 1. Organización del módulo

### Arquitectura objetivo y flujo de dependencias

La integración **T-INT-01** conecta los adaptadores HTTP de **Inventory** ([app/inventory/adapters/inbound/http/router.py](../../app/inventory/adapters/inbound/http/router.py)) y las operaciones de escritura actualmente publicadas de **Orders** ([app/orders/adapters/inbound/http/items.py](../../app/orders/adapters/inbound/http/items.py) y `items_router` en [app/orders/adapters/inbound/http/router.py](../../app/orders/adapters/inbound/http/router.py)) directamente a las dependencias reales de **Identity & Access** y a la infraestructura SQLAlchemy compartida en [app/infrastructure/database.py](../../app/infrastructure/database.py), preservando intactos los núcleos hexagonales y las reglas de negocio de los tres módulos.

```mermaid
flowchart LR
    HTTP["FastAPI app (main.py)"] --> MW["SanitizedExceptionMiddleware"]
    MW --> IDAUTH["Identity DI (require_admin, get_current_user, require_customer)"]
    IDAUTH --> SESSR["get_db_session (lectura users)"]
    SESSR --> SF["get_session_factory (app.state.db_engine)"]
    MW --> INVR["Inventory router (/products)"]
    MW --> ORDR["Orders items_router (/orders/{id}/items, /confirm)"]
    INVR --> IDAUTH
    ORDR --> CID["customer_id -> require_customer"]
    INVR --> SESSW["session_scope(session_factory)"]
    ORDR --> SESSW
    SESSW --> SF
    INVR --> INVUC["Create/List/GetProductUseCase"]
    ORDR --> ORDUC["AddItem/ConfirmOrderUseCase"]
    ORDUC --> LOCK["LockedOrderRepository + InventoryAdapter"]
    INVUC --> PG[("PostgreSQL 17")]
    LOCK --> PG
```

### Componentes existentes que serán reutilizados

| Módulo | Componente reutilizado | Rol en T-INT-01 |
| --- | --- | --- |
| Infraestructura | `create_db_engine`, `create_session_factory`, `session_scope` en [app/infrastructure/database.py](../../app/infrastructure/database.py) | Gestión de un único `Engine` con `hide_parameters=True`, `pool_pre_ping=True` y confirmación/reversión uniforme en límites transaccionales. |
| Composición HTTP | `create_app`, `_lifespan` en [app/main.py](../../app/main.py) | Registro de routers activos, `_state_lock` para inicialización perezosa en `app.state` y `dispose()` único al cierre. |
| Seguridad HTTP | `register_identity_error_handlers`, `SanitizedExceptionMiddleware` en [app/identity/adapters/inbound/error_handlers.py](../../app/identity/adapters/inbound/error_handlers.py) | Traducción uniforme de `IdentityError` (`401`/`403`) y sanitización global HTTP `500` con plantillas seguras de ruta. |
| Autenticación y perfiles | `get_session_factory`, `get_db_session`, `get_current_user`, `require_admin`, `require_customer` en [app/identity/adapters/inbound/dependencies.py](../../app/identity/adapters/inbound/dependencies.py) | Validación real de JWT (`HS256`), existencia en `users`, `is_active=True`, rol vigente y entrega de `AuthenticatedUser`. |
| Inventory | `CreateProductUseCase`, `ListProductsUseCase`, `GetProductUseCase`, `SqlAlchemyProductRepository`, `AvailabilityService`, `StockOperation`, `SqlAlchemyStockReader`, `SqlAlchemyStockWriter` | Sin cambios lógicos ni de persistencia; reciben `AuthenticatedUser` compatible con `VerifiedActor` y sesión de `session_scope`. |
| Orders | `AddItemToOrderUseCase`, `ConfirmOrderUseCase`, `LockedOrderRepository`, `InventoryAdapter`, `items_router` | Sin cambios en reglas de negocio ni bloqueo; reciben `user_id` desde `require_customer` y comparten una sola `Session` en `_order_transaction`. |

### Componentes provisionales que deberán eliminarse

Una vez completada la migración de consumidores y pruebas en `T-INT-01`, se eliminarán de [app/inventory/adapters/inbound/http/router.py](../../app/inventory/adapters/inbound/http/router.py):

- `get_verifier` y el alias `Verifier` (verificador sintético inyectable que devolvía `lambda token: None`).
- `current_actor` provisional (validación parcial en memoria sin consultar firma JWT ni tabla `users`).
- `bearer = OAuth2PasswordBearer(tokenUrl="/auth/token")` duplicado (se reutiliza `oauth2_scheme` desde `Identity`).
- `get_engine()` con `@lru_cache(maxsize=1)` y lectura directa de `os.environ["DATABASE_URL"]` (sustituido por `get_session_factory` compartido).

*(Nota: `router`, `get_current_user_id`, `get_order_repo` y `get_inventory_port` en [app/orders/adapters/inbound/http/router.py](../../app/orders/adapters/inbound/http/router.py) permanecen fuera de `app/main.py` hasta `T-INT-02`, sin alterarse en `T-INT-01`).*

### Archivos a modificar en `T-INT-01` y justificación

| Archivo | Cambio previsto | Justificación |
| --- | --- | --- |
| [app/inventory/adapters/inbound/http/router.py](../../app/inventory/adapters/inbound/http/router.py) | Conectar `POST /products` a `require_admin`, `GET /products` y `GET /products/{product_id}` a `get_current_user`, y `get_repository` a `Depends(get_session_factory)` + `session_scope`; eliminar `get_verifier`, `Verifier`, `current_actor`, `bearer` y `get_engine`. | Cumplir `RF-INT-01` a `RF-INT-04` y `RF-INT-06` usando identidad real e infraestructura compartida. |
| [app/orders/adapters/inbound/http/items.py](../../app/orders/adapters/inbound/http/items.py) | Reemplazar `catalog.current_actor` en `customer_id` por dependencia delgada sobre `Depends(require_customer)` que devuelva `current_user.user_id`; recibir `session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)]` en `item_use_case` y `confirmation_use_case` delegando la transacción en `session_scope(session_factory)`. | Cumplir `RF-INT-01`, `RF-INT-05` y `RF-INT-06` conservando intacto el bloqueo y descuento transaccional en una sola sesión. |
| [tests/unit/inventory/test_products_http.py](../../tests/unit/inventory/test_products_http.py) | Migrar los overrides de `get_verifier` hacia `get_current_user` / `require_admin` conservando los casos unitarios aislados sin PostgreSQL. | Evitar mantener `get_verifier` en producción mientras se conservan pruebas unitarias HTTP rápidas. |
| [tests/integration/inventory/conftest.py](../../tests/integration/inventory/conftest.py) | Sustituir el verificador JWT sintético (`catalog`) y `monkeypatch` de `router.get_engine` por `create_app()` conectado a `get_settings_dependency` y `get_session_factory` sobre el esquema aislado de pruebas, con utilidades de usuarios reales autenticados vía `POST /auth/token` y creación de pedidos en persistencia vinculados a dichos usuarios. | Eliminar autenticación sintética en pruebas integradas (`RF-INT-07`) garantizando `CA-INT-01` a `CA-INT-11`. |
| [tests/integration/inventory/test_products.py](../../tests/integration/inventory/test_products.py), [test_order_items.py](../../tests/integration/inventory/test_order_items.py), [test_confirmation.py](../../tests/integration/inventory/test_confirmation.py), [test_concurrency.py](../../tests/integration/inventory/test_concurrency.py) | Adaptar el aprovisionamiento de actores a usuarios reales (`ADMIN` bootstrap y `CUSTOMER` registrado) con JWT emitido por `POST /auth/token`, agregando cobertura de expiración determinista, usuario eliminado, cuenta inactiva, cambio de rol y reutilización de `Engine`/`session_factory`. | Cubrir `CA-INT-01` a `CA-INT-11` sin debilitar concurrencia ni atomicidad. |
| [tests/integration/inventory/test_product_repository.py](../../tests/integration/inventory/test_product_repository.py) | Aislar `test_catalog_lifecycle` en un esquema temporal dedicado (`inv_lifecycle_<uuid>`) con limpieza en `addCleanup` para no ensuciar el esquema `public` de `inventory_test`. | Permitir ejecuciones repetibles e independientes del orden sin recrear `inventory_test`. |

## 2. Responsabilidades y contratos

### Contratos entre Identity, Inventory y Orders

- **Identity → Inventory:**
  - `POST /products` declara `actor: Annotated[AuthenticatedUser, Depends(require_admin)]`.
  - `GET /products` y `GET /products/{product_id}` declaran `actor: Annotated[AuthenticatedUser, Depends(get_current_user)]`.
  - Dado que `Role(str, Enum)` expone los literales `"ADMIN"` y `"CUSTOMER"`, `AuthenticatedUser(user_id: UUID, role: Role)` satisface estructuralmente el protocolo `VerifiedActor` de [app/inventory/application/use_cases.py](../../app/inventory/application/use_cases.py) sin importar módulos de `Identity` desde `app/inventory/domain/` o `app/inventory/application/`.
- **Identity → Orders (`items_router`):**
  - [app/orders/adapters/inbound/http/items.py](../../app/orders/adapters/inbound/http/items.py) expone `customer_id(current_user: Annotated[AuthenticatedUser, Depends(require_customer)]) -> UUID`, retornando exclusivamente `current_user.user_id`.
  - `AddItemToOrderUseCase` y `ConfirmOrderUseCase` reciben ese `user_id` verificado y aplican `RN-07` (`order.customer_id != user_id` → `UnauthorizedOrderAccessError` → `403`).
- **Orders ↔ Inventory (transaccional):**
  - Se conserva sin cambios la interfaz `InventoryPort` consumida mediante `InventoryAdapter(AvailabilityService(SqlAlchemyStockReader(session)), StockOperation(SqlAlchemyStockWriter(session)))` compartiendo `session` con `LockedOrderRepository(session)`.

## 3. Patrones y decisiones de diseño

### Ciclo de vida del Engine y las sesiones

- `get_settings_dependency` y `get_session_factory` en [app/identity/adapters/inbound/dependencies.py](../../app/identity/adapters/inbound/dependencies.py) inicializan una única vez por instancia FastAPI (`app.state`) el objeto `Settings`, el `Engine` (`create_db_engine`, con `hide_parameters=True` y `pool_pre_ping=True`) y la factoría `sessionmaker` (`autoflush=False`, `autocommit=False`, `expire_on_commit=False`), sincronizados con `app.state._state_lock`.
- Cuando la aplicación crea su propio `Engine` (`app.state._owns_db_engine = True`), `_lifespan` en [app/main.py](../../app/main.py) ejecuta `engine.dispose()` al finalizar la aplicación. En pruebas que inyectan `get_session_factory` mediante `dependency_overrides`, la aplicación no destruye el motor administrado por la fixture.
- Ningún endpoint ni caso de uso crea instancias nuevas de `Engine` por solicitud ni almacena sesiones en variables globales de módulo.

### Límites transaccionales de lectura y escritura

1. **Separación entre validación de identidad y escritura:**
   - `get_current_user` depende de `get_db_session`, abriendo una sesión aislada exclusivamente para validar existencia en `users`, `is_active=True` y coincidencia de `role` mediante `ResolveAuthenticatedUser`.
   - Las operaciones de escritura (`Inventory.get_repository` y `Orders._order_transaction`) obtienen `session_factory` vía `Depends(get_session_factory)` y abren su propia `Session` mediante `session_scope(session_factory)`. De esta manera no se mezclan lecturas de autenticación con bloqueos transaccionales de catálogo o pedidos.
2. **Reutilización de `session_scope` y `scope="function"`:**
   - En `app/infrastructure/database.py`, `session_scope(session_factory)` encapsula el patrón completo de creación de sesión, `yield session`, `session.commit()` al salir sin errores, `session.rollback()` ante cualquier excepción y `session.close()` en `finally`.
   - Su uso resulta compatible con `get_repository` (`Inventory`) y `_order_transaction` (`Orders`):
     - En [app/inventory/adapters/inbound/http/router.py](../../app/inventory/adapters/inbound/http/router.py): `get_repository(session_factory: Annotated[sessionmaker[Session], Depends(get_session_factory)]) -> Iterator[SqlAlchemyProductRepository]` ejecuta `with session_scope(session_factory) as session: yield SqlAlchemyProductRepository(session)`. Con `Depends(get_repository, scope="function")`, el `commit()` ocurre antes de construir y enviar la respuesta HTTP `201`, y cualquier fallo revierte y cierra la sesión.
     - En [app/orders/adapters/inbound/http/items.py](../../app/orders/adapters/inbound/http/items.py): `_order_transaction(session_factory)` ejecuta `with session_scope(session_factory) as session, StockOperation(SqlAlchemyStockWriter(session)) as operation: yield LockedOrderRepository(session), InventoryAdapter(...)`. Al tener `autocommit=False`, la transacción PostgreSQL inicia automáticamente en la primera consulta (`LockedOrderRepository.get_by_id` con `SELECT ... FOR UPDATE`), mantiene los bloqueos durante toda la operación (`AddItemToOrderUseCase` o `ConfirmOrderUseCase`), libera el contexto de `StockOperation` al concluir el caso de uso y ejecuta `session.commit()` dentro de `session_scope` cuando FastAPI cierra `Depends(..., scope="function")` antes de emitir la respuesta HTTP `200`.
   - No se reimplementan procedimientos alternativos de `commit`, `rollback` ni cierre de sesiones.

### Manejo de excepciones y respuestas HTTP

- **Errores de autenticación (`401`):** `InvalidTokenError`, `UserNotFoundError`, `InactiveUserError` y `RoleMismatchError` emitidos por `get_current_user` son capturados por `@app.exception_handler(IdentityError)` en [error_handlers.py](../../app/identity/adapters/inbound/error_handlers.py), devolviendo HTTP `401`, cabecera `WWW-Authenticate: Bearer` y mensaje público fijo.
- **Errores de autorización por perfil (`403`):** `InsufficientPermissionsError` lanzado por `require_admin` (`POST /products`) o `require_customer` (`POST /orders/{id}/items`, `POST /orders/{id}/confirm`) es traducido a HTTP `403` por el manejador global de `IdentityError`. Los intentos de acceso de un `CUSTOMER` sobre pedidos ajenos siguen traduciéndose desde `UnauthorizedOrderAccessError` a HTTP `403` en `items_router`.
- **Errores de negocio propios de `Inventory` y `Orders`:** permanecen sin alteraciones (`400` pedido vacío o cantidad inválida, `404` recurso inexistente, `409` pedido ya confirmado o no en `DRAFT`, `422` validación de esquema, producto ausente o stock insuficiente).
- **Errores inesperados de infraestructura (`500`):** `SanitizedExceptionMiddleware` intercepta cualquier excepción no controlada en rutas de los tres módulos, registra el diagnóstico con método seguro y plantilla de ruta (`_resolve_safe_operation`, sin rutas crudas de cliente) y propaga `SanitizedServerError` sin causa original; tras el `rollback` garantizado en `session_scope` / `get_db_session` para fallos previos o de restricción diferida en `commit`, FastAPI responde `{"detail": "Error interno del servidor."}` con estado `500`. Ante pérdida súbita de conexión en el cierre de `commit`, igualmente se evita devolver éxito HTTP (`200`/`201`) y se propaga el fallo sanitizado.

## 4. Estrategia de persistencia

- No se introducen cambios al modelo físico, `UserModel`, `ProductModel`, `OrderModel`, `OrderItemModel` ni nuevas migraciones (`265d677ad43e (head)` permanece invariable).
- **Solución a la repetibilidad e independencia de orden en `inventory_test` (incidencia observada en `ID-017`):**
  - **Causa raíz identificada:** En [tests/integration/inventory/conftest.py](../../tests/integration/inventory/conftest.py), la fixture `database` crea un esquema temporal único (`inv_<uuid>`), aplica migraciones con `options=-csearch_path={schema}` y ejecuta `DropSchema(..., cascade=True)` al finalizar, dejando intacto el esquema `public`. En cambio, `ProductRepositoryTests.test_catalog_lifecycle` en [tests/integration/inventory/test_product_repository.py](../../tests/integration/inventory/test_product_repository.py) opera directamente sobre el esquema `public` de `inventory_test`, exige `inspect(engine).get_table_names() == []` al inicio, ejecuta `upgrade("head")` → `downgrade("508bfd71d702")` → `upgrade("head")` → `check()` y deja las tablas y filas residuales en `public`, rompiendo cualquier ejecución posterior sobre la misma base `inventory_test`.
  - **Corrección planificada en `T-INT-01`:** Aislar `ProductRepositoryTests.test_catalog_lifecycle` dentro de su propio esquema temporal PostgreSQL (`inv_lifecycle_<uuid>`) usando `CreateSchema`, `options=-csearch_path={schema}` y `addCleanup` para disponer el `Engine` y ejecutar `DropSchema(schema, cascade=True)` (siguiendo el mismo patrón de aislamiento ya utilizado en `tests/integration/inventory/conftest.py`). Con ello, todas las suites podrán ejecutarse repetidamente y en cualquier orden sobre `inventory_test` sin recrear la base de datos.

## 5. Estrategia de pruebas

### Pruebas unitarias aisladas (sin PostgreSQL)

- **Inventory HTTP unitario ([tests/unit/inventory/test_products_http.py](../../tests/unit/inventory/test_products_http.py)):**
  - Conservar la verificación de denegación por defecto (`401` con `WWW-Authenticate: Bearer` cuando no hay overrides ni credenciales) sobre `create_app()` / `app`.
  - Reemplazar los overrides basados en `get_verifier` por overrides de `get_current_user` (para consultas `GET /products`, `GET /products/{product_id}`) y `require_admin` / `get_current_user` (para `POST /products`), manteniendo `get_repository` con doble en memoria y verificando `403`, `422`, `404`, `201` y `200` sin tocar PostgreSQL. *(Nota: al hacer override de `get_current_user` simulando actor `CUSTOMER`, `require_admin` ejecuta realmente `ensure_admin` y rechaza con `403`, probando además el rechazo de autorización real).*
- **Núcleos puros:** Conservar sin cambios ni degradación las suites unitarias de `tests/unit/identity/`, `tests/unit/inventory/` y `tests/unit/orders/`.

### Pruebas de integración con PostgreSQL 17 e Identity real

- **Principios de diseño de fixtures de integración:**
  - Construir la aplicación con `create_app()` y aplicar `dependency_overrides` exclusivamente sobre `get_settings_dependency` (apuntando a `Settings` sintéticos con URL aislada) y `get_session_factory` (apuntando al `sessionmaker` ligado al esquema/base de prueba aislado).
  - **Prohibido en pruebas integradas:** no sustituir `get_current_user`, `require_admin`, `require_customer`, `get_token_service` ni el verificador de autenticación. Todos los tokens válidos se emiten vía `POST /auth/token` contra usuarios reales persistidos en `users` (`run_bootstrap` para `ADMIN` y `POST /auth/register` para `CUSTOMER`).
  - Los pedidos requeridos para pruebas de `POST /orders/{id}/items` y `POST /orders/{id}/confirm` (dado que `POST /orders` está fuera de alcance en `T-INT-01`) se crean mediante fixture de persistencia insertando filas en `orders` cuyo `customer_id` corresponde al `UUID` real de un `CUSTOMER` registrado previamente en `users`.
- **Escenarios obligatorios de cobertura:**
  1. **Autenticación y autorización por perfil (`CA-INT-01`, `CA-INT-02`, `CA-INT-03`):**
     - `ADMIN` autenticado vía `POST /auth/token` crea productos (`201`) y consulta catálogo/detalle (`200`); recibe `403` en `POST /orders/{id}/items` y `POST /orders/{id}/confirm`.
     - `CUSTOMER` autenticado vía `POST /auth/token` consulta catálogo/detalle con `stock` exacto (`200`), agrega ítems (`200`) y confirma sus pedidos (`200`); recibe `403` en `POST /products` incluso enviando `"role": "ADMIN"` en el cuerpo.
     - Todos los casos de `401` y `403` emplean solicitudes con rutas y cuerpos válidos para aislar la causa del rechazo.
  2. **Credenciales inválidas, expiración determinista y vigencia en BD (`CA-INT-04`, `CA-INT-05`):**
     - Tokens ausentes, esquema `Basic`, malformados, firma alterada y claims incompletos en los endpoints de `Inventory` y `Orders` → `401` con `WWW-Authenticate: Bearer` sin filtrar tokens en respuestas ni logs.
     - **Token expirado:** generado determinísticamente mediante `PyJWTTokenService(..., expire_minutes=5, clock=lambda: datetime.now(timezone.utc) - timedelta(minutes=10)).create_access_token(...)` con la misma clave configurada en `Settings` de prueba (sin `time.sleep` ni alterar el verificador de producción) → `401`.
     - **Cuenta inactiva (`is_active=False`):** actualización real en `users` tras emitir JWT → `401` en `Inventory` y `Orders`.
     - **Cambio de rol en BD:** degradar `ADMIN` a `CUSTOMER` o promover un `CUSTOMER` (respetando la unicidad de `ADMIN`) tras emitir JWT → `401` en `Inventory` y `Orders`.
     - **Usuario eliminado:** crear un `CUSTOMER` sin pedidos ni referencias FK que impidan su eliminación, obtener su JWT vía `POST /auth/token`, eliminar su fila de `users` y verificar rechazo `401` en catálogo y en endpoints de `Orders`.
  3. **Propiedad y anti-suplantación (`CA-INT-06`):**
     - Dos clientes reales registrados (`owner` y `other`) mediante `POST /auth/register`: `other` intenta agregar ítems o confirmar el pedido de `owner` (incluso enviando `customer_id`/`user_id` del propietario en payload o query) y recibe `403` sin alterar el pedido ni el stock.
  4. **Infraestructura compartida, ciclo de vida y atomicidad (`CA-INT-07`, `CA-INT-08`, `CA-INT-09`):**
     - Comprobar que solicitudes sucesivas a `Identity` (`/auth/register`, `/auth/token`), `Inventory` (`/products`) y `Orders` (`/orders/{id}/items`, `/orders/{id}/confirm`) reutilizan el mismo `app.state.db_engine` y `app.state.session_factory`, abren sesiones `Session` distintas por operación y liberan el `Engine` administrado (`dispose()`) al cerrar `TestClient(create_app())`.
     - Verificar confirmación previa a respuestas HTTP exitosas (`201`/`200`) consultando desde una `Session` independiente.
     - Conservar `test_commit_failure` verificando HTTP `500` genérico (`{"detail": "Error interno del servidor."}`), `SanitizedServerError` sin `__cause__`, plantilla segura en logs y `rollback` íntegro sin descuentos parciales (`snapshot == before`).
  5. **Concurrencia real y repetibilidad (`CA-INT-10`, `CA-INT-11`):**
     - Mantener los tres escenarios de `tests/integration/inventory/test_concurrency.py` (`last_unit`, `same_order`, `add_item`) autenticando con tokens reales emitidos por `POST /auth/token` y conservando `Barrier(2)` sobre PostgreSQL 17.
     - Ejecutar al menos dos corridas seguidas de `tests/integration/inventory/` sobre el mismo PostgreSQL sin recrear `inventory_test`, comprobando que `test_catalog_lifecycle` y la suite completa pasan de forma determinista.

### Secuencia de implementación mediante TDD

1. **Ciclo 1 (RED → GREEN — Repetibilidad de persistencia):** aislar `test_product_repository.py::test_catalog_lifecycle` en esquema temporal y verificar múltiples ejecuciones consecutivas de `tests/integration/inventory/`.
2. **Ciclo 2 (RED → GREEN — `Inventory` HTTP con `Identity` y sesión compartida):** actualizar/escribir pruebas RED en `tests/unit/inventory/test_products_http.py` y `tests/integration/inventory/test_products.py` exigiendo `require_admin`, `get_current_user`, `get_session_factory` y vigencia en `users`; migrar `app/inventory/adapters/inbound/http/router.py` eliminando `get_verifier`, `current_actor`, `bearer` y `get_engine` (manteniendo `catalog` usable por `items.py` hasta el Ciclo 3, o coordinando ambos en el mismo bloque TDD si ya están migrados los tests). *Nota de orden limpio:* en el ciclo de migración de tests unitarios/integración se migran primero `items.py` + `inventory/router.py` en pasos TDD consecutivos o sin dejar rotos los imports intermedios.
3. **Ciclo 3 (RED → GREEN — `Orders` escritura integrada con `require_customer` e infraestructura compartida):** escribir pruebas RED en `tests/integration/inventory/test_order_items.py`, `test_confirmation.py` y `test_concurrency.py` usando `create_app()`, `POST /auth/token` real, reloj determinista, usuario eliminado/inactivo/rol cambiado y verificación de `Engine`/sesiones compartidas; implementar en `app/orders/adapters/inbound/http/items.py` el reemplazo de `catalog.current_actor` y `catalog.get_engine()` por `require_customer` y `get_session_factory` + `session_scope`; eliminar finalmente los símbolos provisionales restantes en `inventory/router.py`.
4. **Ciclo 4 (REFACTOR y REGRESIÓN):** verificar eliminación completa de código provisional en `Inventory`/`items.py`, comprobar independencia de núcleos (`CA-INT-12`), compilar con `compileall` y ejecutar toda la suite unitaria e integración combinada sobre PostgreSQL 17 aislado.

### Trazabilidad cambios ↔ criterios de aceptación

| Criterio | Componentes y pruebas responsables |
| --- | --- |
| `CA-INT-01` | `inventory/router.py`, `orders/items.py`, `dependencies.py` ↔ `test_products.py`, `test_order_items.py`, `test_confirmation.py` |
| `CA-INT-02` | `require_admin` y `get_current_user` en `inventory/router.py` ↔ `test_products_http.py`, `test_products.py` |
| `CA-INT-03` | `customer_id` sobre `require_customer` en `orders/items.py` ↔ `test_order_items.py`, `test_confirmation.py` |
| `CA-INT-04` | `oauth2_scheme`, `PyJWTTokenService`, `error_handlers.py` ↔ `test_products.py`, `test_order_items.py`, `test_confirmation.py` |
| `CA-INT-05` | `ResolveAuthenticatedUser` vía `get_current_user` ↔ pruebas de usuario eliminado, `is_active=False` y cambio de rol en `test_products.py` / `test_order_items.py` |
| `CA-INT-06` | `customer_id` (`require_customer`) + casos de uso de `Orders` ↔ `test_order_items.py`, `test_confirmation.py` |
| `CA-INT-07` | `get_session_factory`, `app.state.db_engine`, `_lifespan` (`main.py`) ↔ pruebas de instancia única de `Engine`, sesiones aisladas y `dispose()` |
| `CA-INT-08` | `session_scope` en `inventory/router.py` y `orders/items.py` + `StockOperation` + `LockedOrderRepository` ↔ `test_products.py`, `test_order_items.py`, `test_confirmation.py` |
| `CA-INT-09` | `SanitizedExceptionMiddleware` (`_resolve_safe_operation`) + `session_scope` ↔ `test_confirmation.py::test_commit_failure` |
| `CA-INT-10` | `orders/items.py` + `LockedOrderRepository` + `SqlAlchemyStockWriter` ↔ `test_concurrency.py` |
| `CA-INT-11` | `tests/integration/inventory/conftest.py`, `test_product_repository.py`, `tests/unit/inventory/test_products_http.py` |
| `CA-INT-12` | Revisión de imports de dominio y aplicación (`Identity`, `Inventory`, `Orders`) + suite unitaria sin PostgreSQL |

## 6. Dependencias con otros módulos

### Coordinación y límites con módulos y tareas futuras

- **Identity & Access:** no requiere cambios funcionales; sus dependencias `get_current_user`, `require_admin`, `require_customer`, `get_session_factory` y `get_db_session` ya cumplen el contrato requerido.
- **Inventory y Orders:** únicamente se adaptan los adaptadores HTTP de entrada ([app/inventory/adapters/inbound/http/router.py](../../app/inventory/adapters/inbound/http/router.py) y [app/orders/adapters/inbound/http/items.py](../../app/orders/adapters/inbound/http/items.py)) junto con las pruebas HTTP y fixtures correspondientes, conservando autorías y sin alterar lógica de dominio, aplicación ni adaptadores outbound.
- **Dependencias de tareas posteriores (fuera de alcance en `T-INT-01`):**
  - `T-INT-02` reutilizará `get_current_user`, `require_customer` y `get_session_factory` al habilitar `POST /orders`, `GET /orders` y `GET /orders/{order_id}`.
  - `T-INT-03` resolverá precios autoritativos de catálogo, el tratamiento de `tax_rate` y validación acumulada sobre `items_router`.
  - `T-INT-04` agregará la FK `order_items.product_id -> products.id`, timestamps UTC y estandarización HTTP transversal.
  - `T-INT-05` cerrará la verificación E2E completa y seguimiento de `INC-CI-01`.

### Riesgos técnicos y mitigaciones

| Riesgo | Impacto | Mitigación planificada |
| --- | --- | --- |
| Ruptura simultánea entre `inventory/router.py` y `orders/items.py` durante la transición | `items.py` importa `catalog.current_actor` y `catalog.get_engine()` de `inventory/router.py`. | Migrar primero `orders/items.py` para usar `require_customer` y `get_session_factory` (o migrar ambos adaptadores antes de eliminar los símbolos de `inventory/router.py`) y validar con la suite completa. |
| Aislamiento por esquema en PostgreSQL cuando `create_app()` recibe `get_session_factory` | En `conftest.py` de `Inventory`, cada prueba corre en un esquema `inv_<uuid>` mediante `-csearch_path={schema}`; si alguna conexión usa `Settings` normal sin `options`, apuntaría a `public`. | Hacer override de `get_session_factory` en la fixture HTTP de pruebas para entregar el `sessionmaker` ligado al `Engine` aislado con `search_path={schema}` (sin modificar el verificador de autenticación ni el comportamiento de producción). |
| Orden de ejecución en `inventory_test` | Segunda corrida de `test_catalog_lifecycle` falla por tablas en `public`. | Aislar `test_catalog_lifecycle` en su propio esquema temporal `inv_lifecycle_<uuid>` con `DropSchema` en `addCleanup`. |
| Uso de `app` global compartida entre suites unitarias y de integración | `dependency_overrides` residuales pueden contaminar pruebas posteriores si falla una prueba. | Instanciar aplicaciones aisladas con `create_app()` en fixtures de integración y restaurar `app.dependency_overrides` con `try/finally` o `addCleanup` donde se pruebe `app` por defecto. |
| Pérdida súbita de conexión exactamente durante el cierre de `commit` | Resultado transaccional potencialmente incierto en BD pese a retornar HTTP `500`. | Garantizar rollback en fallos controlados de transacción/restricción diferida, retornar siempre HTTP `500` genérico sin confirmar éxito al cliente y documentar explícitamente la limitación ante caída de red en el instante final del `commit`. |
| Bloqueo remoto por `INC-CI-01` | GitHub Actions sigue fallando en `actions/checkout@v4` (código `128`). | Mantener validación completa local reproducible en PostgreSQL 17 aislado y atender `INC-CI-01` en su alcance correspondiente sin alterar `.github/workflows/tests.yml` en `T-INT-01`. |

*(Sin cambios en [requirements.txt](../../requirements.txt): no se requiere incorporar dependencias adicionales para ejecutar `T-INT-01`).*

---

## 7. Extensión del plan técnico para T-INT-02, T-INT-03 y T-INT-04

### Bloque T-INT-02 · Consolidación HTTP y consultas por perfil en Orders
- **Consolidación de routers:** Unificar `router` e `items_router` en un único `router` (`APIRouter(prefix="/orders", tags=["orders"])`) en [app/orders/adapters/inbound/http/router.py](../../app/orders/adapters/inbound/http/router.py) montado en [app/main.py](../../app/main.py). Eliminar `get_current_user_id`, `get_order_repo`, `get_inventory_port`, cachés globales y [in_memory_stock.py](../../app/orders/adapters/outbound/inventory/in_memory_stock.py) del código productivo, trasladando el doble de pruebas necesario hacia `tests/unit/orders/fakes.py`.
- **Casos de uso y puerto `OrderRepository`:** Añadir `list_all() -> List[Order]` en `OrderRepository` y `SqlAlchemyOrderRepository` (con `joinedload` y orden determinista). Extender `GetOrderUseCase.execute(..., is_admin: bool = False)` y `ListOrdersUseCase.execute(..., is_admin: bool = False)` para habilitar consulta global únicamente cuando `actor.role == Role.ADMIN`.
- **Dependencias reales en [items.py](../../app/orders/adapters/inbound/http/items.py):** `POST /orders` usa `customer_id` (`require_customer`) + `session_scope(session_factory)` (`scope="function"`); `GET /orders` y `GET /orders/{order_id}` usan `get_current_user` + `get_db_session` (lectura sin `commit`); `OrderResponse` incluye `total: Decimal` calculado con `order.calculate_total()`.

### Bloque T-INT-03 · Precios autoritativos desde catálogo, cantidades acumuladas y RN-06
- **Contrato hexagonal `Inventory` ↔ `Orders`:** Añadir `get_price(product_id: UUID) -> Decimal | None` en `StockReader` y `SqlAlchemyStockReader`; exponer `get_unit_price(product_id: UUID) -> Decimal` en `AvailabilityService` (lanzando `inventory.ProductNotFoundError`) y en `InventoryPort` / `InventoryAdapter` (traduciendo a `orders.ProductNotFoundError`).
- **Esquemas y validación de entrada:** `AddItemRequest` (`ConfigDict(extra="forbid")`) admite únicamente `product_id: UUID` y `quantity: int = Field(strict=True, ge=-2_147_483_648, le=2_147_483_647)` (rechaza `extra`, tipos no enteros y desbordamientos `INTEGER` con HTTP `422`, y `<= 0` en dominio con `400`). `ProductInput` valida `name` no vacío, `price: Decimal` con `gt=Decimal("0")`, `max_digits=12`, `decimal_places=2`, `allow_inf_nan=False`, y `stock` entero `0..2_147_483_647`.
- **Cálculo `RN-06` y demanda acumulada:** `OrderItem.calculate_total()` retorna exclusivamente `self.calculate_subtotal()` (`unit_price * quantity` con `ROUND_HALF_UP`), sin sumar `tax_rate`; `OrderItem` conserva `tax_rate: Decimal = Decimal("0.0000")` por compatibilidad física. `AddItemToOrderUseCase` consulta `get_unit_price(product_id)`, calcula `accumulated_quantity = existing_quantity + quantity`, verifica `check_availability(product_id, accumulated_quantity)` y delega a `Order.add_item` conservando el `unit_price` snapshot histórico si el producto ya existía en `DRAFT`.

### Bloque T-INT-04 · Migración de integridad referencial, UTC y estandarización HTTP
- **Nueva migración Alembic sobre `265d677ad43e`:** Verifica previamente mediante SQL no destructivo la ausencia de huérfanos en `order_items.product_id` (fallando explícitamente sin borrar datos si existen) y crea `fk_order_items_product_id_products` (`order_items.product_id -> products.id`, `ondelete="RESTRICT"`), `ck_orders_status`, `ck_order_items_quantity_positive`, `ck_order_items_unit_price_positive` y `ck_products_price_positive`, reflejados de manera idéntica en `OrderModel`, `OrderItemModel` y `ProductModel`.
- **Timestamps UTC:** `Order`, `CreateOrderUseCase`, `OrderModel` (`default`/`onupdate`) y `OrderMapper` unifican fechas conscientes de zona horaria (`timezone.utc`), rechazando o normalizando fechas ingenuas en el límite de persistencia igual que `Identity`.
- **Estandarización HTTP y pruebas:** Actualizar `HTTP_422_UNPROCESSABLE_CONTENT`, `ConfigDict` en esquemas de `Orders`, ampliación de `_SAFE_VALIDATION_LOC_SEGMENTS` para campos no secretos de `Orders`/`Inventory`, preservación de referencias vivas en `test_shared_engine_lifecycle_and_session_isolation_across_modules`, adaptación de pruebas de producto inexistente a la FK real conservando atomicidad, y suite E2E HTTP real completa.

---

## 8. Cierre de T-INT-05 (auditoría, Docker Compose y pipeline CI)

- **Validación acumulada y precios finitos (`Product`, `OrderItem`, `AddItemToOrderUseCase`, PostgreSQL `CHECK`):** sumar todas las líneas del mismo producto en `AddItemToOrderUseCase`, rechazar `NaN`/`Infinity`/escala `> 2`/desbordamiento de `Numeric(12, 2)` en dominio y reforzar `ck_products_price_positive` y `ck_order_items_unit_price_positive` (`> 0 AND <> 'NaN'::numeric AND <= 9999999999.99`) en los modelos ORM y la migración `ece841d6ab2e`, con pruebas unitarias e integración directas.
- **Limpieza documental y Compose:** actualizar el encabezado de [app/main.py](../../app/main.py) y retirar montajes y servicios externos de IA de [docker-compose.yml](../../docker-compose.yml), ejecutando verificación integral en stack temporal aislado (construcción, PostgreSQL 17, Alembic, `bootstrap_cli`, HTTP E2E, reinicio `db`/`api`, pruebas dentro del contenedor y configuraciones inválidas).
- **Estrategia de checkout en CI (`.github/workflows/tests.yml`):** inicializar con `--object-format=sha256` cuando `EXPECTED_SHA` tenga 64 caracteres, descargar referencias existentes (`+refs/heads/*:refs/remotes/origin/*` y `GITHUB_REF` si difiere) y validar estrictamente `HEAD == github.sha` antes de PostgreSQL 17, Alembic y `pytest`.
