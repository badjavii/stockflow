# Especificación: Integración funcional (T-INT-01 y hoja de ruta de integración)

Estado: aprobada. Responsable: Javier Otero (coordinación técnica e integración, con participación de Gustavo Morales y Marco Girotto).

## 1. Objetivo y alcance

### Propósito general de integración

Tras la consolidación estructural del PR #9 (`b2f1afb` en `develop`) —que unificó la `Base` declarativa en [app/infrastructure/database.py](../../app/infrastructure/database.py), la cadena de migraciones Alembic en `265d677ad43e (head)`, la composición centralizada de FastAPI en [app/main.py](../../app/main.py) y la sanitización global de errores en [app/identity/adapters/inbound/error_handlers.py](../../app/identity/adapters/inbound/error_handlers.py)—, esta especificación establece el marco común de integración funcional entre **Identity & Access**, **Inventory** y **Orders**.

### Alcance detallado de T-INT-01: Autenticación real e infraestructura compartida

La primera tarea (**T-INT-01**) tiene como objetivo sustituir los mecanismos provisionales de autenticación y de conexión SQLAlchemy utilizados por **Inventory** y por las operaciones de escritura actualmente publicadas de **Orders** (`items_router`), integrándolos con las dependencias reales de **Identity & Access** y la infraestructura compartida de base de datos.

Cubre específicamente las siguientes rutas activas en [app/main.py](../../app/main.py):

- `POST /products` (`Inventory`).
- `GET /products` (`Inventory`).
- `GET /products/{product_id}` (`Inventory`).
- `POST /orders/{order_id}/items` (`Orders` — escritura integrada con `Inventory`).
- `POST /orders/{order_id}/confirm` (`Orders` — confirmación transaccional integrada con `Inventory`).

Los endpoints de **Identity & Access** (`POST /auth/register`, `POST /auth/token`) y `GET /health` permanecen operativos y sirven de base para emitir y verificar credenciales reales.

### Diagnóstico técnico del estado actual (`b2f1afb`)

A partir de la inspección directa del código integrado en `develop`, se identifican los siguientes componentes provisionales, motores independientes y contratos vigentes:

| Área | Componente observado | Situación actual en `b2f1afb` | Brecha para T-INT-01 |
| --- | --- | --- | --- |
| Autenticación HTTP Inventory | `get_verifier`, `current_actor`, `bearer` en [app/inventory/adapters/inbound/http/router.py](../../app/inventory/adapters/inbound/http/router.py) | `get_verifier()` devuelve `lambda token: None` (`401` por defecto salvo override en pruebas); `current_actor` valida únicamente estructura de `VerifiedActor(user_id, role)` sin verificar firma JWT ni estado persistido en `users`. | Sustituir por `get_current_user` / `require_admin` (o adaptadores delgados que los reutilicen) para validar firma `HS256`, expiración, existencia en `users`, `is_active=True` y perfil vigente. |
| Autenticación HTTP Orders (`items_router`) | `customer_id` en [app/orders/adapters/inbound/http/items.py](../../app/orders/adapters/inbound/http/items.py) | Depende de `catalog.current_actor` provisional de Inventory y comprueba manualmente `actor.role != "CUSTOMER"` devolviendo `HTTPException(403)`. | Sustituir por `require_customer` (o dependencia delgada sobre `require_customer`) entregando exclusivamente `AuthenticatedUser.user_id` verificado. |
| Motor y sesiones Inventory | `get_engine`, `get_repository` en [app/inventory/adapters/inbound/http/router.py](../../app/inventory/adapters/inbound/http/router.py) | `@lru_cache(maxsize=1)` crea un `Engine` propio con `create_engine(os.environ["DATABASE_URL"])`, sin usar `Settings`, `normalize_sqlalchemy_database_url`, `hide_parameters=True`, `pool_pre_ping=True` ni liberación en `_lifespan`. | Reutilizar `get_session_factory` / `session_scope` / `app.state.db_engine` de [app/identity/adapters/inbound/dependencies.py](../../app/identity/adapters/inbound/dependencies.py) y [app/infrastructure/database.py](../../app/infrastructure/database.py). |
| Transacción compartida Orders-Inventory | `_order_transaction`, `item_use_case`, `confirmation_use_case` en [app/orders/adapters/inbound/http/items.py](../../app/orders/adapters/inbound/http/items.py) | Abre `with Session(catalog.get_engine()) as session, session.begin():` reuniendo en una única sesión `LockedOrderRepository(session)`, `AvailabilityService(SqlAlchemyStockReader(session))`, `StockOperation(SqlAlchemyStockWriter(session))` e `InventoryAdapter`. | Conservar exactamente esta composición y límite transaccional en una sola `Session`, cambiando la fuente de `Engine`/sesión hacia la infraestructura compartida. |
| Contratos de persistencia Orders | [app/orders/adapters/outbound/persistence/repository.py](../../app/orders/adapters/outbound/persistence/repository.py) y [app/orders/adapters/outbound/inventory/adapter.py](../../app/orders/adapters/outbound/inventory/adapter.py) | `LockedOrderRepository` usa `with_for_update=True, populate_existing=True` y `flush()` sin commits propios; `InventoryAdapter` delega en `AvailabilityService` y `StockOperation` sin gestionar commits ni traducciones fuera de dominio. | Mantener sin cambios estructurales en esta tarea. |
| Rutas provisionales excluidas de Orders | `router`, `get_current_user_id`, `get_order_repo`, `get_inventory_port` en [app/orders/adapters/inbound/http/router.py](../../app/orders/adapters/inbound/http/router.py) | No están montadas en [app/main.py](../../app/main.py); usan `UUID("550e8400-e29b-41d4-a716-446655440000")`, `Mock(spec=OrderRepository)` e `InMemoryStockInventoryPort`. | Fuera del alcance de `T-INT-01`; corresponden a `T-INT-02`. |
| Pruebas HTTP de Inventory | [tests/integration/inventory/conftest.py](../../tests/integration/inventory/conftest.py), `test_products.py`, `test_order_items.py`, `test_confirmation.py`, `test_concurrency.py` y [tests/unit/inventory/test_products_http.py](../../tests/unit/inventory/test_products_http.py) | Las pruebas de integración sustituyen `router.get_verifier` con JWT sintético local y `monkeypatch` sobre `router.get_engine`, sin registrar usuarios ni autenticar vía `POST /auth/token` ni validar `is_active` o cambio de rol en `users`. | Migrar los escenarios HTTP integrados hacia Identity real (`POST /auth/token` y tabla `users`), conservando las pruebas de concurrencia, persistencia directa (`test_product_repository.py`, `test_stock_writer.py`) y unitarias aisladas pertinentes. |
| Infraestructura común | [app/main.py](../../app/main.py) y [app/identity/adapters/inbound/error_handlers.py](../../app/identity/adapters/inbound/error_handlers.py) | Ya gestiona `_lifespan` (`_state_lock`, `db_engine.dispose()`) y `SanitizedExceptionMiddleware` global con plantillas seguras de ruta. | Conservar sin regresiones al conectar Inventory y Orders. |

### Dependencias de tareas posteriores (`T-INT-02` a `T-INT-05`)

Las siguientes tareas quedan identificadas únicamente en sus dependencias respecto a `T-INT-01`, sin desarrollar todavía sus especificaciones detalladas:

- **T-INT-02 (Rutas completas de Orders y consulta global por perfil):** depende de `T-INT-01` para reutilizar `get_current_user`, `require_customer` y la factoría de sesiones compartida en `POST /orders`, `GET /orders` y `GET /orders/{order_id}`, incorporando la consulta administrativa global (`RF-09`) separada de las operaciones reservadas al cliente propietario (`RN-ID-07`).
- **T-INT-03 (Integridad de precios de catálogo y validación acumulada al agregar ítems):** depende de `T-INT-01` (transacción e identidad reales sobre `items_router`) y de `T-INT-02` (flujo completo de creación y modificación de pedidos) para sustituir `unit_price` suministrado por el cliente por el precio autoritativo del catálogo persistido, definir el tratamiento de `tax_rate` (sin presuponer su existencia actual en la tabla `products`) y validar la demanda acumulada en líneas repetidas.
- **T-INT-04 (Integridad referencial de líneas, coherencia UTC y estandarización HTTP transversal):** depende de `T-INT-01` a `T-INT-03` para incorporar la clave foránea `order_items.product_id -> products.id`, unificar marcas temporales UTC conscientes de zona horaria en `Orders` y armonizar las respuestas HTTP de error entre módulos.
- **T-INT-05 (Verificación integral E2E, Compose y cierre de CI):** depende de `T-INT-01` a `T-INT-04` y de la resolución de la incidencia remota en CI para validar el sistema completo de extremo a extremo, persistencia tras reinicio y pipeline automatizado.

## 2. Actores, entidades y relaciones

### Actores

- **ADMIN autenticado:** usuario activo en `users` con perfil `Role.ADMIN` y JWT vigente emitido por Identity. Autorizado para registrar productos (`POST /products`) y consultar el catálogo (`GET /products`, `GET /products/{product_id}`), sin autorización para modificar o confirmar pedidos (`HTTP 403`).
- **CUSTOMER autenticado:** usuario activo en `users` con perfil `Role.CUSTOMER` y JWT vigente emitido por Identity. Autorizado para consultar el catálogo (`GET /products`, `GET /products/{product_id}`) y modificar o confirmar exclusivamente pedidos propios (`POST /orders/{order_id}/items`, `POST /orders/{order_id}/confirm`), sin autorización para crear productos (`HTTP 403`).
- **Solicitante no autenticado o con credencial inválida:** visitante o cliente cuyo token falta, tiene esquema incorrecto, firma inválida, expiración vencida o corresponde a un usuario inexistente, desactivado (`is_active=False`) o cuyo rol persistido difiere del token.

### Contratos y relaciones entre módulos

- **Contrato de identidad (`AuthenticatedUser`):** `Identity` entrega `AuthenticatedUser(user_id: UUID, role: Role)` desde `get_current_user`, `require_admin` y `require_customer`. Dado que `Role` hereda de `str, Enum` (`"ADMIN"`, `"CUSTOMER"`), satisface el protocolo `VerifiedActor` de `Inventory` sin introducir acoplamientos desde el dominio o aplicación de `Inventory` y `Orders` hacia `app.identity`.
- **Contrato de sesión y transacción (`app.infrastructure.database`):** `app.state` mantiene un único `Engine` y `sessionmaker[Session]` compartido por aplicación, inicializados perezosamente bajo cerrojo y liberados al cierre en `_lifespan`. Cada operación HTTP utiliza una `Session` aislada sin compartir sesiones entre solicitudes concurrentes.
- **Relación transaccional Orders–Inventory:** en `POST /orders/{order_id}/items`, `LockedOrderRepository` bloquea la fila del pedido, `AvailabilityService` (`SqlAlchemyStockReader`) consulta disponibilidad sin bloquear productos ni descontar existencias y persiste el ítem dentro de la misma `Session`. En `POST /orders/{order_id}/confirm`, `LockedOrderRepository`, `SqlAlchemyStockWriter` e `InventoryAdapter` operan sobre una misma `Session` transaccional para bloquear el pedido, bloquear los productos en orden de UUID, descontar existencias y persistir el pedido `CONFIRMED` antes de responder.

## 3. Requerimientos funcionales

### Requisitos base del enunciado vinculados (`specs/requirements.md`)

- **RF-03:** Autenticar credenciales y emitir JWT; validar identidad y perfil.
- **RF-04:** Autorizar operaciones por perfil (`Identity` y módulos consumidores).
- **RF-05:** Crear productos como `ADMIN` con nombre, descripción opcional, precio y cantidad.
- **RF-06:** Consultar productos, detalle y disponibilidad según permisos.
- **RF-08:** Agregar productos y cantidades a pedidos propios.
- **RF-10:** Confirmar pedidos propios y descontar stock conforme a reglas de negocio.

### Requerimientos derivados de integración para T-INT-01

- **RF-INT-01 *(derivado de RF-03, RF-04 y arquitectura hexagonal)*:** Utilizar directamente `require_admin` para `POST /products`, `get_current_user` para `GET /products` y `GET /products/{product_id}`, y `require_customer` para las escrituras publicadas de `Orders` (admitiendo en `Orders` una dependencia delgada que extraiga `AuthenticatedUser.user_id`), eliminando `get_verifier`, `current_actor` y `bearer` duplicado una vez migrados sus consumidores y pruebas, sin duplicar decodificación JWT ni consultas de autenticación.
- **RF-INT-02 *(derivado de RF-03 y RN-ID-06)*:** Obtener `user_id` (`UUID`) y `role` (`Role`) exclusivamente desde `AuthenticatedUser`, exigiendo validación criptográfica y temporal del JWT, existencia del usuario en `users`, estado activo (`is_active=True`) y coincidencia entre el claim `role` del token y el perfil vigente en base de datos.
- **RF-INT-03 *(derivado de RF-05 y RN-08)*:** Restringir `POST /products` exclusivamente al perfil `ADMIN` autenticado y vigente, rechazando a `CUSTOMER` con HTTP `403` independientemente de cualquier atributo adicional en el cuerpo de la solicitud.
- **RF-INT-04 *(derivado de RF-06)*:** Permitir `GET /products` y `GET /products/{product_id}` tanto a `ADMIN` como a `CUSTOMER` autenticados y vigentes, manteniendo los mismos valores exactos de `stock`.
- **RF-INT-05 *(derivado de RF-08, RF-10, RN-07 y RN-ID-07)*:** Restringir `POST /orders/{order_id}/items` y `POST /orders/{order_id}/confirm` exclusivamente al perfil `CUSTOMER` autenticado y vigente, suministrando `AuthenticatedUser.user_id` a los casos de uso de `Orders` para conservar la validación de propiedad y rechazar tanto a `ADMIN` como a otros clientes mediante HTTP `403`.
- **RF-INT-06 *(derivado de arquitectura compartida e infraestructura)*:** Eliminar el `Engine` independiente (`get_engine()`) de [app/inventory/adapters/inbound/http/router.py](../../app/inventory/adapters/inbound/http/router.py) y conectar `Inventory` y `Orders` (`items.py`) a `get_session_factory` y al ciclo de vida compartido en `app.state`.
- **RF-INT-07 *(derivado de verificación integrada)*:** Sustituir las pruebas HTTP de integración basadas únicamente en verificadores JWT sintéticos por escenarios end-to-end que registren o inicialicen usuarios reales en PostgreSQL, obtengan tokens mediante `POST /auth/token` y ejerciten autorización, caducidad, desactivación y cambio de rol reales, manteniendo las pruebas unitarias aisladas pertinentes.

## 4. Requerimientos no funcionales

- **RNF-02 (Rechazo de autenticación inválida):** Toda operación en `/products`, `/products/{product_id}`, `/orders/{order_id}/items` y `/orders/{order_id}/confirm` debe rechazar con HTTP `401` y cabecera `WWW-Authenticate: Bearer` cualquier petición sin token Bearer, con token inválido o expirado, o vinculada a un usuario eliminado, inactivo (`is_active=False`) o cuyo perfil haya cambiado.
- **RNF-03 (Atomicidad transaccional y confirmación previa a la respuesta):** Toda operación de escritura en `Inventory` y `Orders` confirma su transacción completa antes de devolver una respuesta HTTP exitosa (`201` o `200`). Específicamente, `POST /orders/{order_id}/confirm` ejecuta bloqueo del pedido, bloqueo de productos, descuento de existencias y persistencia del pedido dentro de una única transacción; `POST /orders/{order_id}/items` bloquea el pedido y consulta disponibilidad sin descontar existencias; y `POST /products` persiste el producto en su propia transacción. Ante cualquier rechazo de negocio o fallo controlado antes o durante la validación de restricciones del `commit` (como `IntegrityError` diferido), el servidor garantiza `rollback` sin cambios parciales; ante una pérdida súbita de conexión durante el cierre del `commit` cuyo resultado transaccional resulte incierto, el servidor no devuelve éxito HTTP (`200`/`201`) ni da por confirmada la operación.
- **RNF-04 (Prevención de stock negativo y doble descuento bajo concurrencia):** La integración con `Identity` y el `Engine` compartido debe conservar intactas las garantías de serialización (`SELECT FOR UPDATE`, orden determinista por UUID y restricciones `CHECK`) y superar los escenarios concurrentes en PostgreSQL 17.
- **RNF-05 (Persistencia tras reinicio):** Los productos creados, las existencias actualizadas y los pedidos e ítems confirmados permanecen persistidos en PostgreSQL tras reiniciar los servicios o contenedores.
- **RNF-06 y RNF-07 (Independencia del núcleo y testabilidad):** Los dominios y casos de uso de `Identity`, `Inventory` y `Orders` continúan sin importar FastAPI, SQLAlchemy ni PyJWT, y sus pruebas unitarias siguen ejecutándose con dobles sin requerir PostgreSQL.
- **RNF-09 (Protección de secretos y sanitización global):** Conservar `hide_parameters=True` en el `Engine` compartido y la sanitización global de [SanitizedExceptionMiddleware](../../app/identity/adapters/inbound/error_handlers.py) en todas las rutas, devolviendo HTTP `500` genérico ante fallos inesperados sin exponer tokens, contraseñas, URLs de base de datos, detalles SQL ni rutas crudas del cliente en respuestas o logs.
- **RNF-10 (Coherencia de contratos HTTP de error):** Responder en formato estándar `{"detail": ...}` diferenciando `401` (`WWW-Authenticate: Bearer` para errores de autenticación y vigencia de identidad), `403` (perfil insuficiente o pedido ajeno), `404` (recurso inexistente), `409` (estado incompatible) y `422` (validación o indisponibilidad/stock en confirmación e ítems).

## 5. Reglas de negocio

- **RN-01 a RN-05:** Conservan íntegramente su comportamiento ya especificado en `Orders` e `Inventory` (cantidades mayores que cero, rechazo de pedido vacío, todo-o-nada por disponibilidad/stock, descuento único en confirmación y rechazo de doble confirmación), sin modificar la lógica de negocio de `Orders` ni los mecanismos de bloqueo y descuento de `Inventory`.
- **RN-06 *(alcance temporal hasta T-INT-03)*:** Se conserva temporalmente el cálculo monetario vigente en `Orders` a partir de `unit_price` y `tax_rate` suministrados por línea; `RN-06` no se declara completamente satisfecha hasta `T-INT-03`, donde se definirá el uso de precios de catálogo y el tratamiento de `tax_rate`.
- **RN-07 (Propiedad exclusiva de pedidos del cliente):** El `user_id` recibido por `AddItemToOrderUseCase` y `ConfirmOrderUseCase` proviene exclusivamente del `AuthenticatedUser` verificado por `Identity`; ningún campo de cabecera personalizada, cuerpo JSON o parámetro de ruta puede suplantar al propietario ni operar sobre pedidos ajenos (`403`).
- **RN-08 (Administración exclusiva de catálogo por ADMIN):** Solo `ADMIN` autenticado puede ejecutar `POST /products`; `CUSTOMER` recibe `403` aun si envía campos adicionales como `role` en la petición.
- **RN-ID-06 (Vigencia de identidad en persistencia):** La validez del JWT exige verificación criptográfica/temporal y confirmación vigente en tabla `users` (`id`, `is_active=True`, `role` coincidente) antes de ejecutar operaciones de catálogo o pedidos.
- **RN-ID-07 (Separación de perfiles sin herencia automática):** `ADMIN` no hereda permisos de cliente sobre `POST /orders/{order_id}/items` ni `POST /orders/{order_id}/confirm`, recibiendo `403 Forbidden`.

## 6. Restricciones, fuera de alcance e incidencias

### Restricciones técnicas y metodológicas

- **RT-01 a RT-07:** Se mantienen todas las restricciones del proyecto (FastAPI sin UI, PostgreSQL 17 con UUID PK/FK, OAuth2 + JWT `HS256` exclusivos `ADMIN`/`CUSTOMER`, arquitectura hexagonal, Docker Compose, SDD/TDD/Doxygen y cero secretos versionados).
- **Preservación de autorías y lógica:** Conservar las contribuciones, convenciones Doxygen y lógica de negocio implementadas por Javier Otero, Gustavo Morales y Marco Girotto; no duplicar lógica de dominio de `Inventory` ni `Orders` en las dependencias de integración.
- **Separación de sesiones:** La validación de identidad (`get_current_user`) utiliza una sesión aislada de lectura vía `get_db_session`, independiente de la transacción de escritura abierta por `Inventory` o `Orders` (`session.begin()` / `session_scope`), evitando mantener bloqueos abiertos innecesariamente o acoplar commits entre capas.
- **Etapa actual:** Esta entrega cubre únicamente el análisis técnico y la especificación; no modifica código funcional, `plan.md`, `tasks.md` ni dependencias en [requirements.txt](../../requirements.txt).

### Fuera de alcance en T-INT-01

Quedan explícitamente excluidos de `T-INT-01` (reservados para `T-INT-02` a `T-INT-05`):

- Implementación y publicación HTTP de `POST /orders`, `GET /orders` y `GET /orders/{order_id}`.
- Consulta administrativa global de pedidos para `ADMIN` (`RF-09`).
- Modificaciones del cálculo monetario (`RN-06`).
- Sustitución de `unit_price` enviado por el cliente en `POST /orders/{order_id}/items` por el precio autoritativo del catálogo, definición del tratamiento de `tax_rate` (sin presuponer su existencia en `products`) y validación acumulada de stock al incrementar líneas repetidas en `DRAFT`.
- Nuevas restricciones referenciales en base de datos (como `ForeignKey("products.id")` en `order_items.product_id`).
- Refactorizaciones generales de los módulos o cambios en la estructura del pipeline CI.

### Incidencia en CI (`INC-CI-01`)

- **Incidencia `INC-CI-01` (GitHub Actions checkout SHA):** En ejecución remota de GitHub Actions tras el merge `b2f1afb`, `actions/checkout@v4` falló al descargar el commit con código `128` (`object-format=sha256` en el repositorio e intento de fetch directo por SHA). En `T-INT-05` se actualizó [.github/workflows/tests.yml](../../.github/workflows/tests.yml) para inicializar con el formato de objeto correspondiente, descargar referencias existentes (`+refs/heads/*:refs/remotes/origin/*` y `GITHUB_REF` cuando corresponda) y verificar exactamente `HEAD == github.sha` antes de ejecutar migraciones y pruebas. **No se declara resuelto el CI remoto hasta disponer de una ejecución exitosa en GitHub Actions.**

## 7. Criterios de aceptación

- **CA-INT-01 *(RF-03, RF-05, RF-06, RF-08, RF-10, RT-03)*:** Dado un usuario `ADMIN` y un usuario `CUSTOMER` activos en `users`, cuando obtienen su JWT mediante `POST /auth/token` y lo envían en `Authorization: Bearer`, `ADMIN` puede operar sobre `POST /products`, `GET /products` y `GET /products/{product_id}`, y `CUSTOMER` puede operar sobre `GET /products`, `GET /products/{product_id}`, `POST /orders/{order_id}/items` y `POST /orders/{order_id}/confirm` sobre sus propios pedidos.
- **CA-INT-02 *(RF-04, RF-05, RF-06, RN-08, RNF-10)*:** Cuando un `CUSTOMER` intenta invocar `POST /products` (incluso enviando `"role": "ADMIN"` o campos adicionales), recibe HTTP `403` sin crear el producto; cuando tanto `ADMIN` como `CUSTOMER` invocan `GET /products` o `GET /products/{product_id}`, reciben HTTP `200` con el mismo valor exacto de `stock` (incluido `0`) sin modificar existencias.
- **CA-INT-03 *(RF-04, RF-08, RF-10, RN-ID-07, RNF-10)*:** Cuando un `ADMIN` con JWT válido intenta invocar `POST /orders/{order_id}/items` o `POST /orders/{order_id}/confirm`, la operación se rechaza con HTTP `403` antes de modificar ítems, estado del pedido o stock.
- **CA-INT-04 *(RF-03, RNF-02, RNF-09, RNF-10)*:** Cuando cualquier ruta protegida de `Inventory` o `Orders` (`POST /products`, `GET /products`, `GET /products/{product_id}`, `POST /orders/{order_id}/items`, `POST /orders/{order_id}/confirm`) se invoca sin cabecera `Authorization`, con esquema distinto a `Bearer`, con token malformado, con firma inválida o con JWT expirado, responde HTTP `401` con cabecera `WWW-Authenticate: Bearer` sin ejecutar lógica de catálogo/pedidos y sin filtrar el token en respuestas ni logs.
- **CA-INT-05 *(RF-03, RF-ID-04, RN-ID-06, RNF-02)*:** Dado un JWT criptográficamente válido y no expirado emitido previamente por `POST /auth/token`, si el usuario es eliminado de `users`, marcado con `is_active=False` o su columna `role` cambia en base de datos, cualquier invocación posterior a las rutas protegidas de `Inventory` o `Orders` se rechaza con HTTP `401` y cabecera `WWW-Authenticate: Bearer`.
- **CA-INT-06 *(RF-04, RF-08, RF-10, RN-07, RT-02)*:** Dado un `CUSTOMER` autenticado con JWT válido que intenta agregar ítems o confirmar un pedido perteneciente a otro `customer_id`, o intenta enviar identificadores alternativos para actuar como otro usuario, `Orders` recibe exclusivamente el `AuthenticatedUser.user_id` verificado y rechaza la operación sobre pedidos ajenos con HTTP `403` dejando intactos pedido y stock.
- **CA-INT-07 *(RF-INT-06, RNF-06, RT-04)*:** Las rutas activas de `Inventory` y `Orders` (`items_router`) obtienen sus sesiones desde el `sessionmaker` y `Engine` compartidos de [app/infrastructure/database.py](../../app/infrastructure/database.py) configurados con `hide_parameters=True`, sin instanciar un `Engine` propio mediante `create_engine(os.environ["DATABASE_URL"])` y liberando el `Engine` único al cierre de `_lifespan`.
- **CA-INT-08 *(RF-05, RF-08, RF-10, RNF-03, RF-INT-06)*:** Al ejecutar `POST /products`, `POST /orders/{order_id}/items` (bloqueo de pedido y consulta de disponibilidad sin descuento) y `POST /orders/{order_id}/confirm` (bloqueo de pedido, bloqueo de productos, descuento y persistencia en una única `Session`) en PostgreSQL 17 real, una ejecución válida confirma la transacción antes de devolver HTTP `201`/`200`; cualquier rechazo de negocio (`400`, `403`, `404`, `409`, `422`) o fallo controlado durante la transacción o restricción diferida en `commit` ejecuta `rollback` completo sin descuentos parciales ni cambios de estado, mientras una pérdida de conexión durante el cierre del `commit` nunca responde HTTP `200`/`201`.
- **CA-INT-09 *(RNF-03, RNF-09, RNF-10)*:** Ante un fallo inesperado de infraestructura (como `IntegrityError` diferido o fallo de sesión en `commit`) en rutas de `Inventory` o `Orders`, `SanitizedExceptionMiddleware` registra el diagnóstico con plantilla de ruta segura (sin rutas crudas controladas por el cliente) y devuelve HTTP `500` genérico (`{"detail": "Error interno del servidor."}`) tras revertir fallos controlados de transacción, sin exponer URLs de conexión, credenciales, nombres internos de restricciones ni trazas al cliente.
- **CA-INT-10 *(RNF-04, RN-03, RN-04, RN-05)*:** Con autenticación JWT real de `Identity` e infraestructura compartida, se mantienen aprobadas las pruebas concurrentes en PostgreSQL 17 para compra de última unidad (`200` y `422`, stock final `0`), confirmaciones simultáneas del mismo pedido (`200` y `409`, descuento único) y adición concurrente durante confirmación.
- **CA-INT-11 *(RF-INT-07, RNF-07)*:** Las pruebas HTTP de integración que dependían exclusivamente de verificadores JWT sintéticos pasan a autenticarse mediante usuarios reales y `POST /auth/token`, mientras se conservan las pruebas unitarias aisladas (incluyendo casos HTTP unitarios con dobles/overrides y casos puros de dominio/aplicación) y las pruebas directas de persistencia PostgreSQL sin debilitar aserciones de atomicidad.
- **CA-INT-12 *(RNF-06, RT-04)*:** Los módulos de dominio y aplicación de `Identity`, `Inventory` y `Orders` permanecen sin importar `FastAPI`, `SQLAlchemy`, `PyJWT` ni implementaciones concretas entre sí.

### Decisiones adoptadas (aprobadas para T-INT-01)

1. **Uso directo de dependencias de Identity y eliminación de mecanismos provisionales:** [app/inventory/adapters/inbound/http/router.py](../../app/inventory/adapters/inbound/http/router.py) utilizará directamente `require_admin` en `POST /products` y `get_current_user` en `GET /products` y `GET /products/{product_id}`; [app/orders/adapters/inbound/http/items.py](../../app/orders/adapters/inbound/http/items.py) utilizará `require_customer` mediante una dependencia delgada que extraiga `AuthenticatedUser.user_id`. Una vez migrados consumidores y pruebas, se eliminarán `get_verifier`, `current_actor`, `bearer` duplicado y `get_engine` de `Inventory`.
2. **Infraestructura compartida y límites transaccionales:** Se reutilizará `get_session_factory` junto con la infraestructura compartida de [app/infrastructure/database.py](../../app/infrastructure/database.py), prefiriendo `session_scope` cuando resulte compatible con el límite transaccional existente y manteniendo `scope="function"` en las dependencias de escritura para asegurar el `commit` antes de enviar respuestas HTTP exitosas, conservando separada la sesión de validación de identidad (`get_db_session`).
3. **Estrategia de pruebas unitarias e integradas:** Conservar los dobles únicamente en pruebas unitarias aisladas (adaptando los overrides en [tests/unit/inventory/test_products_http.py](../../tests/unit/inventory/test_products_http.py) hacia las dependencias reales) y migrar las pruebas HTTP integradas de `Inventory` y `Orders` a usuarios reales en PostgreSQL autenticados mediante `POST /auth/token`, sin sustituir el verificador de autenticación.
4. **Acotación estricta de `T-INT-01`:** Mantener fuera de `T-INT-01` las rutas excluidas de `Orders`, consulta administrativa global, cambios en precios/impuestos/cálculo monetario, validación acumulada de cantidades, nuevas migraciones/FKs y la resolución de `INC-CI-01`.

---

## 8. Especificación funcional de T-INT-02, T-INT-03 y T-INT-04

### Bloque T-INT-02 · Completar rutas y consulta por perfil de Orders (`RF-07`, `RF-09`, `RN-07`, `RN-ID-07`)

- **RF-INT-08:** Publicar e integrar `POST /orders`, `GET /orders` y `GET /orders/{order_id}` en un único `APIRouter` consolidado de `Orders` conectado a [app/main.py](../../app/main.py) sin duplicar rutas ni mantener repositorios simulados, identidades fijas (`get_current_user_id`), caches globales ni `InMemoryStockInventoryPort` en código productivo.
- **RF-INT-09:** `POST /orders` queda restringido exclusivamente a `CUSTOMER` (`require_customer`), creando un pedido `DRAFT` en PostgreSQL dentro de `session_scope` (`scope="function"`) y devolviendo HTTP `201` con `total: Decimal` (`"0.00"`). `ADMIN` recibe HTTP `403`.
- **RF-INT-10:** `GET /orders` y `GET /orders/{order_id}` resuelven la identidad vigente mediante `get_current_user`: `CUSTOMER` lista y consulta exclusivamente sus propios pedidos (`403` ante pedidos ajenos); `ADMIN` lista todos los pedidos del sistema (`OrderRepository.list_all()`) y consulta cualquier pedido existente por UUID sin adquirir permisos de creación, modificación ni confirmación. Toda respuesta `OrderResponse` incluye `total: Decimal`.

### Bloque T-INT-03 · Precios autoritativos, cantidades acumuladas y `RN-06` (`RF-08`, `RN-01`, `RN-06`)

- **RF-INT-11:** En `POST /orders/{order_id}/items`, eliminar `unit_price` y `tax_rate` como entradas aceptadas por el cliente (`AddItemRequest` estricto con `extra="forbid"`). El precio unitario se obtiene exclusivamente desde el catálogo persistido (`products`) a través de `InventoryPort` manteniendo la independencia hexagonal.
- **RN-06 *(cumplimiento conforme al enunciado original)*:** El total del pedido (`Order.calculate_total()`) y de cada línea (`OrderItem.calculate_total()`) se calcula en `Decimal` (redondeo `ROUND_HALF_UP` a 2 decimales) exclusivamente como suma de `unit_price * quantity`, sin incorporar impuestos adicionales. Si `tax_rate` se conserva en `OrderItemModel` por compatibilidad histórica del esquema, permanece en `Decimal("0.0000")`, no es editable por el cliente ni afecta el cálculo del total.
- **RF-INT-12:** Al incrementar un producto ya existente en `DRAFT`, `Order.add_item` conserva intacto el `unit_price` histórico original de la línea aun cuando cambie el precio del catálogo, y `AddItemToOrderUseCase` valida frente a `InventoryPort` la **cantidad acumulada** (`existing_quantity + quantity`). El descuento de existencias sigue ocurriendo exclusivamente en `POST /orders/{order_id}/confirm`.
- **RF-INT-13:** Validar enteros positivos para cantidades (`400` ante `<= 0` en dominio, `422` fuera de rango `INTEGER` de PostgreSQL o tipos inválidos), precios monetarios positivos válidos (`price > 0`, `Numeric(12, 2)`, finitos) y longitudes/límites compatibles con PostgreSQL.

### Bloque T-INT-04 · Integridad referencial, UTC y estandarización HTTP (`RT-02`, `RNF-03`, `RNF-04`, `RNF-09`, `RNF-10`)

- **RNF-INT-02 *(derivado de RT-02 y RN-01)*:** Incorporar mediante nueva migración Alembic posterior a `265d677ad43e (head)` (sin reescribir migraciones anteriores ni borrar registros existentes) la clave foránea `fk_order_items_product_id_products` (`order_items.product_id -> products.id`), detectando y reportando cualquier registro huérfano antes de crearla, junto con restricciones `CHECK` alineadas con el modelo ORM (`ck_orders_status`, `ck_order_items_quantity_positive`, `ck_order_items_unit_price_positive`, `ck_products_price_positive`).
- **RNF-INT-03:** Unificar las marcas temporales de `Orders` (`Order`, `CreateOrderUseCase`, `OrderModel`, `OrderMapper`) en UTC consciente de zona horaria (`timezone.utc`), conservando coherencia con `Identity`.
- **RNF-INT-04 *(RNF-10, RNF-09)*:** Estandarizar las respuestas HTTP de error (`{"detail": ...}`, códigos HTTP vigentes sin constantes obsoletas, `WWW-Authenticate: Bearer` en `401`, sanitización de `RequestValidationError` y errores inesperados HTTP `500` vía `SanitizedExceptionMiddleware`).

### Criterios de aceptación adicionales (`CA-INT-13` a `CA-INT-22`)

- **CA-INT-13 *(RF-07, RN-ID-07, RNF-03)*:** `CUSTOMER` autenticado crea pedidos propios en `POST /orders` (`201`, `total: "0.00"`), mientras `ADMIN` y usuarios sin autenticación vigente reciben `403` y `401` respectivamente.
- **CA-INT-14 *(RF-09, RN-07, RN-ID-07)*:** En `GET /orders` y `GET /orders/{order_id}`, cada `CUSTOMER` recibe solo sus pedidos (`403` en ajenos) y `ADMIN` consulta los pedidos de todos los clientes (`200` con `total`), rechazando `404` cuando no existen.
- **CA-INT-15 *(RF-INT-08)*:** En código productivo de `Orders` no existen rutas duplicadas, `get_current_user_id` fijo, repositorios `Mock` ni `InMemoryStockInventoryPort`.
- **CA-INT-16 *(RF-08, RF-INT-11, RNF-10)*:** `POST /orders/{order_id}/items` toma el `unit_price` real del catálogo y rechaza con HTTP `422` intentos de enviar `unit_price`, `tax_rate` o campos extra.
- **CA-INT-17 *(RF-08, RN-06, RF-INT-12)*:** Al modificar el precio del producto en catálogo después de agregar una línea, un segundo incremento sobre el mismo producto conserva el precio snapshot inicial y calcula `total` únicamente como suma `unit_price * quantity` sin impuestos.
- **CA-INT-18 *(RF-08, RF-INT-12, RN-03)*:** Si el stock es `3` y el pedido `DRAFT` ya tiene `2` unidades, intentar agregar `2` más (`acumulado=4`) se rechaza con HTTP `422` sin descontar stock ni alterar las `2` unidades previas.
- **CA-INT-19 *(RF-INT-13, RNF-10)*:** Entradas con cantidad `<= 0` producen `400`, tipos/rangos inválidos fuera de `INTEGER` o precios negativos/no positivos/fuera de `Numeric(12, 2)` producen `422`.
- **CA-INT-20 *(RT-02, RNF-INT-02)*:** Existe migración Alembic única sobre `265d677ad43e (head)` con `fk_order_items_product_id_products` y `CHECK`s; ante registros huérfanos en `order_items`, `upgrade` falla explícitamente sin eliminar datos; `alembic check` no reporta diferencias frente al ORM.
- **CA-INT-21 *(RNF-INT-03, RNF-INT-04)*:** Todos los timestamps creados/leídos en `Orders` tienen `tzinfo` UTC (`utcoffset == 0`), las respuestas de error cumplen `{"detail": ...}` sin filtrar datos internos y `test_shared_engine_lifecycle_and_session_isolation_across_modules` conserva referencias vivas a las sesiones verificadas.
- **CA-INT-22 *(RF-01 a RF-10, RNF-03, RNF-04)*:** Flujo E2E completo exclusivamente mediante la API HTTP real (`bootstrap ADMIN` → registro y login de 2 `CUSTOMER` → alta `ADMIN` de productos → consulta catálogo → creación de pedidos → adición autoritativa y cálculo total → confirmación y descuento → consulta propia y global `ADMIN` → rechazos de ajenos, cantidades inválidas, manipulación de precio, stock insuficiente y doble confirmación) junto a concurrencia PostgreSQL 17 y repetibilidad sin recrear `inventory_test`.

---

## 9. Cierre final (`T-INT-05`): auditoría, Docker Compose y verificación de aceptación

- **Auditoría de dominio y persistencia:** `AddItemToOrderUseCase` acumula cantidades sumando **todas** las líneas existentes del mismo producto (incluyendo posibles duplicados históricos). Tanto `Product` como `OrderItem` y las restricciones PostgreSQL (`ck_products_price_positive`, `ck_order_items_unit_price_positive`) rechazan precios negativos, cero, no finitos (`NaN`, `Infinity`) o fuera de `Numeric(12, 2)` (`<= 9999999999.99`).
- **Despliegue Docker Compose (`RT-05`, `RNF-05`, `RNF-08`):** [docker-compose.yml](../../docker-compose.yml) ejecuta exclusivamente `db` (PostgreSQL 17) y `api` (StockFlow construido desde `Dockerfile`) sin depender de montajes del código del host ni servicios externos de IA, garantizando persistencia tras reinicio y fallo seguro ante configuraciones inválidas.
- **CA-INT-23 *(RF-08, RN-01, RN-03, RNF-10)*:** Ante líneas históricas duplicadas del mismo producto en un pedido, `AddItemToOrderUseCase` suma todas las líneas al validar stock disponible; `Product`, `OrderItem`, `ProductInput` y PostgreSQL rechazan `NaN`, `Infinity` y valores fuera de `Numeric(12, 2)`.
- **CA-INT-24 *(RNF-05, RNF-08, RNF-09, RT-05)*:** Un stack Docker Compose aislado (`Mounts == []`, sin servicios de IA) construye, migra (`ece841d6ab2e`), ejecuta `bootstrap_cli` idempotente, supera peticiones HTTP reales de extremo a extremo (`/health`, `/docs`, `/auth/*`, `/products*`, `/orders*`), conserva todos los datos tras `restart db api` y falla con código distinto de cero sin arrancar Uvicorn ni filtrar secretos ante configuraciones inválidas.
