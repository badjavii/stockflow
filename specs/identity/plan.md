# Plan de implementación: Identity & Access

Estado: aprobada. Basado en [spec.md](spec.md) (estado: aprobada). Responsable: Javier Otero (badjavii).

## 1. Organización del módulo

El módulo mantiene la estructura hexagonal en `app/identity/`, conservando todos los `__init__.py` vacíos sin encabezados ni `.gitkeep` y reutilizando el modelo ORM `users` ya integrado en `develop` por el módulo Orders. Al implementar cada archivo Python no vacío será obligatorio aplicar la convención de documentación estilo Doxygen definida en [convenciones](../../docs/conventions.md).

### Estado actual y estructura de archivos objetivo

```text
app/identity/
├── domain/
│   ├── exceptions.py          # Excepciones de dominio e invariantes
│   └── models.py              # Role, User, AuthenticatedUser, invariantes de email/password
├── application/
│   ├── ports/
│   │   ├── password_hasher.py # Protocolo PasswordHasher
│   │   ├── token_service.py   # Protocolo TokenService y TokenPayload
│   │   └── user_repository.py # Protocolo UserRepository
│   ├── authenticate_user.py   # Caso de uso OAuth2 / emisión JWT (valida is_active)
│   ├── bootstrap_admin.py     # Caso de uso de inicialización idempotente de ADMIN
│   ├── register_customer.py   # Caso de uso de registro público de CUSTOMER
│   └── resolve_identity.py    # Caso de uso de validación de JWT y vigencia en BD
└── adapters/
    ├── inbound/
    │   ├── bootstrap_cli.py   # Procedimiento explícito CLI post-migraciones / pre-arranque
    │   ├── dependencies.py    # get_current_user, require_admin, require_customer
    │   ├── error_handlers.py  # Traducción de excepciones de dominio a HTTP (detail)
    │   ├── router.py          # Endpoints POST /auth/register y POST /auth/token
    │   └── schemas.py         # Esquemas Pydantic estrictos (extra="forbid")
    └── outbound/
        ├── argon2_hasher.py   # Adaptador pwdlib[argon2] para PasswordHasher
        ├── jwt_token_service.py # Adaptador PyJWT (HS256, longitud mínima de 32 bytes)
        └── persistence/
            ├── models.py      # [EXISTENTE en develop] UserModel -> tabla users (adaptar a Base común)
            ├── mapper.py      # Mapeo explícito User (password_hash) <-> UserModel (hashed_password)
            └── user_repository.py # Adaptador PostgreSQL/SQLAlchemy para UserRepository
```

### Archivos de infraestructura y entorno compartidos (pendientes de ejecutar en la etapa correspondiente)

Las decisiones arquitectónicas sobre infraestructura común quedan aprobadas por la coordinación técnica; su ejecución en código se realizará de manera coordinada sin modificar todavía Orders ni Inventory fuera de su hito:

```text
app/infrastructure/
├── config.py                  # Settings con pydantic-settings (DATABASE_URL, JWT_*, ADMIN_*)
└── database.py                # Engine SQLAlchemy, Base declarativa común y sesión por unidad de ejecución

alembic/
├── env.py                     # Configurar URL desde DATABASE_URL y Base.metadata común
└── versions/
    ├── 000000000000_create_users_table.py     # [EXISTENTE - NO REESCRIBIR]
    ├── 508bfd71d702_create_orders_tables.py   # [EXISTENTE - NO REESCRIBIR]
    └── <rev>_add_users_constraints.py         # [NUEVA] CHECK role + índice único parcial ADMIN

app/main.py                    # Registro centralizado de routers (identity, inventory, orders)
docker-compose.yml             # Secuencia migración -> bootstrap ADMIN -> arranque normal API
tests/
├── unit/identity/             # Pruebas unitarias puras sin PostgreSQL
└── integration/identity/      # Pruebas con PostgreSQL aislado, HTTP, concurrencia y bootstrap
```

## 2. Responsabilidades y contratos

### Dominio (`app/identity/domain/`)

- **`Role` (`str, Enum`):** valores exclusivos `ADMIN` y `CUSTOMER`.
- **`User` (dataclass):** `id: UUID`, `email: str`, `password_hash: str`, `role: Role`, `created_at: datetime` (UTC), `is_active: bool = True`, `full_name: str | None = None` y `updated_at: datetime | None = None`. Valida correo normalizado (`strip().lower()` y formato válido) y pertenencia de `role` a `Role`. En dominio se utiliza el nombre `password_hash`; el adaptador de persistencia lo mapea a la columna existente `hashed_password`.
- **`AuthenticatedUser` (dataclass congelado):** `user_id: UUID`, `role: Role`. Contrato mínimo e inmutable exportado a `inventory` y `orders`.
- **Validadores de entrada en dominio / aplicación:**
  - Normalización de correo: `email.strip().lower()`.
  - Política de contraseña (aplicable tanto a `CUSTOMER` como a `ADMIN`): longitud entre `15` y `128` caracteres, sin modificar el contenido recibido (no aplicar `strip()`) y rechazando contraseñas compuestas exclusivamente por espacios (`plain_password.strip() == ""`).
- **Excepciones de dominio (`exceptions.py`):** derivadas de `IdentityError`:
  - `InvalidEmailError`, `InvalidPasswordError` (invariantes → `422`).
  - `EmailAlreadyExistsError` (unicidad de correo → `409`).
  - `InvalidCredentialsError`, `InvalidTokenError`, `UserNotFoundError`, `InactiveUserError`, `RoleMismatchError` (autenticación o identidad no vigente → `401`).
  - `InsufficientPermissionsError` (perfil insuficiente → `403`).
  - `AdminBootstrapConfigError`, `AdminBootstrapConflictError` (errores controlados de inicialización administrativa).
  - `PersistenceConflictError` / `IdentityPersistenceError` (errores de persistencia distintos de conflictos de correo o unicidad administrativa, sin enmascarar fallos inesperados).

### Puertos (`app/identity/application/ports/`)

Definidos con `typing.Protocol` (ISP, DIP), sin clases base genéricas ni operaciones superfluas:

- **`UserRepository`:**
  - `get_by_id(self, user_id: UUID) -> User | None`
  - `get_by_email(self, email: str) -> User | None`
  - `exists_by_role(self, role: Role) -> bool`
  - `add(self, user: User) -> User` *(ejecuta inserción dentro del control transaccional; traduce violación de correo único a `EmailAlreadyExistsError`, violación de índice único parcial de `ADMIN` a `AdminBootstrapConflictError` y otros errores de integridad a error de persistencia diferenciado)*.
- **`PasswordHasher`:**
  - `hash(self, plain_password: str) -> str`
  - `verify(self, plain_password: str, password_hash: str) -> bool`
- **`TokenService`:**
  - `TokenPayload` (dataclass congelado): `user_id: UUID`, `role: Role`.
  - `create_access_token(self, user_id: UUID, role: Role) -> str`
  - `decode_access_token(self, token: str) -> TokenPayload` *(exige firma `HS256`, vigencia `exp` y presencia de claims `sub`, `role`, `iat`, `exp`; ante fallo lanza `InvalidTokenError`)*.

### Casos de uso (`app/identity/application/`)

1. **`RegisterCustomer`:** normaliza y valida correo, valida política de contraseña (15–128 caracteres, no solo espacios, sin alterar contenido), comprueba unicidad previa por `get_by_email`, genera `UUID` y marca temporal UTC (`datetime.now(timezone.utc)`), calcula `password_hash` con `PasswordHasher`, construye `User` con `Role.CUSTOMER` y `is_active=True`, y persiste mediante `UserRepository.add`.
2. **`AuthenticateUser`:** normaliza correo, obtiene usuario vía `get_by_email`, verifica hash mediante `PasswordHasher.verify` y comprueba `user.is_active`. Ante usuario inexistente, contraseña incorrecta o usuario inactivo (`is_active=False`), lanza `InvalidCredentialsError` uniforme (`401`). Emite JWT mediante `TokenService.create_access_token`.
3. **`BootstrapAdmin`:** valida `ADMIN_EMAIL` y `ADMIN_PASSWORD` (incluyendo longitud 15–128 y rechazo de solo espacios; lanza `AdminBootstrapConfigError` si faltan o son inválidos sin exponer secretos), normaliza `ADMIN_EMAIL` y consulta `get_by_email`:
   - Si existe con `Role.ADMIN`: concluye de forma idempotente sin crear duplicados ni sobrescribir contraseña.
   - Si existe con `Role.CUSTOMER`: lanza `AdminBootstrapConflictError` sin elevar privilegios.
   - Si no existe por ese correo, verifica `exists_by_role(Role.ADMIN)`: si ya existe otro `ADMIN` con un correo distinto, lanza `AdminBootstrapConflictError`.
   - Si no existe ningún `ADMIN`, intenta persistir `User` con `Role.ADMIN`. Ante conflicto concurrente de correo (`EmailAlreadyExistsError`) o de índice único parcial (`AdminBootstrapConflictError`), revierte limpiamente la unidad fallida (savepoint/rollback) y reconsulta por correo: si el registro concurrente ya es `ADMIN` con ese mismo correo concluye idempotente; si es `CUSTOMER` o existe otro `ADMIN` distinto, lanza `AdminBootstrapConflictError`.
4. **`ResolveAuthenticatedUser`:** valida el token Bearer mediante `TokenService.decode_access_token` (firma, expiración y claims obligatorios `sub`, `role`, `iat`, `exp`), consulta `UserRepository.get_by_id(payload.user_id)`, verifica que el usuario exista (`UserNotFoundError`), esté activo (`is_active=True`, si no `InactiveUserError`) y conserve el mismo perfil (`user.role == payload.role`, si no `RoleMismatchError`), retornando `AuthenticatedUser(user_id=user.id, role=user.role)`.
5. **Reglas de autorización:** funciones acotadas que verifican `AuthenticatedUser.role`, diferenciando `Role.ADMIN` (`require_admin`) de `Role.CUSTOMER` (`require_customer`), lanzando `InsufficientPermissionsError` (`403`) cuando el perfil no corresponda.

### Adaptadores de entrada (`app/identity/adapters/inbound/`)

- **`POST /auth/register`:** esquema Pydantic estricto (`ConfigDict(extra="forbid")`) que acepta únicamente `email` y `password`. Rechaza campos adicionales (incluido `role`) y entradas inválidas con HTTP `422` sin devolver ni registrar contraseñas en errores. Responde `201 Created` con `id`, `email`, `role` y `created_at` (sin `password`, `hashed_password`, `is_active` ni campos administrativos).
- **`POST /auth/token`:** acepta formulario OAuth2 (`OAuth2PasswordRequestForm`: `username` como correo electrónico, `password`). Responde `200 OK` con `access_token` y `token_type: "bearer"`.
- **Dependencias FastAPI (`dependencies.py`):**
  - `OAuth2PasswordBearer(tokenUrl="/auth/token")`.
  - `get_current_user`: resuelve `AuthenticatedUser` ejecutando `ResolveAuthenticatedUser`.
  - `require_admin`: exige `AuthenticatedUser.role == Role.ADMIN` (`403` si es `CUSTOMER`).
  - `require_customer`: exige `AuthenticatedUser.role == Role.CUSTOMER` (`403` si es `ADMIN`, evitando que un administrador adquiera operaciones reservadas al cliente propietario).
- **Mapeo de errores HTTP (`error_handlers.py`):** formato estándar FastAPI `{"detail": "..."}`:
  - `InvalidCredentialsError`, `InvalidTokenError`, `UserNotFoundError`, `InactiveUserError`, `RoleMismatchError` → `401 Unauthorized` con cabecera `WWW-Authenticate: Bearer`.
  - `InsufficientPermissionsError` → `403 Forbidden`.
  - `EmailAlreadyExistsError` → `409 Conflict`.
  - `InvalidEmailError`, `InvalidPasswordError` / validación Pydantic → `422 Unprocessable Entity` (asegurando que ningún manejador o mensaje incluya contraseñas, hashes, secretos ni exposición involuntaria de tokens).

## 3. Patrones y decisiones de diseño

- **Arquitectura hexagonal estricta:** `domain` sin dependencias externas; `application` depende solo de `domain` y `ports`; `adapters` implementan o invocan `application`.
- **Segregación de interfaces (ISP) e inversión de dependencias (DIP):** protocolos pequeños y específicos sin repositorios ni clases base genéricas (KISS/YAGNI).
- **Seguridad criptográfica (`pwdlib[argon2]` y `PyJWT`):**
  - Hashing con `PasswordHash.recommended()` (Argon2).
  - JWT `HS256` validando al inicializar `PyJWTTokenService` que `JWT_SECRET_KEY` tenga una longitud mínima de 32 bytes (`len(secret.encode("utf-8")) >= 32`). Las claves deben generarse mediante una fuente aleatoria criptográficamente segura; la comprobación de 32 bytes verifica únicamente la longitud mínima y no constituye una medición de entropía.
  - Claims obligatorios en generación y decodificación: `sub` (`str(user_id)`), `role` (`ADMIN` | `CUSTOMER`), `iat` y `exp` (duración configurable vía `JWT_EXPIRE_MINUTES`, `60` minutos por defecto).
- **Infraestructura SQLAlchemy compartida y control transaccional:**
  - `app/infrastructure/database.py` centralizará una única `Base` declarativa común, el `Engine` y la factoría de sesiones (`Session` por unidad de ejecución HTTP o CLI).
  - Los repositorios **no ejecutan `commit()` independientes**; el límite transaccional de cada operación de escritura confirma la transacción (`commit()`) **antes de devolver una respuesta exitosa** y ejecuta `rollback()` ante error no recuperado.
  - **Recuperación diferenciada de `IntegrityError`:** `SqlAlchemyUserRepository.add` ejecutará `session.begin_nested()` (savepoint) alrededor de `add` + `flush()`. Si ocurre `IntegrityError`, el savepoint revierte limpiamente sin corromper la sesión externa y se inspecciona el error subyacente (`pgcode` / `constraint_name`) para distinguir con precisión:
    1. Violación de unicidad de correo (`uq_users_email` / `users_email_key`) → `EmailAlreadyExistsError`.
    2. Violación del índice único parcial de administrador (`uq_users_single_admin`) → `AdminBootstrapConflictError`.
    3. Cualquier otro `IntegrityError` (p. ej. `CHECK` o `NOT NULL`) → excepción diferenciada de persistencia (`IdentityPersistenceError`) sin enmascararlo como correo duplicado.
- **Registro centralizado de routers:** `app/main.py` registrará los routers de `identity`, `inventory` y `orders` desde el punto de entrada HTTP, evitando que los módulos invoquen `app.include_router` por su cuenta.
- **Secuencia de implementación recomendada (TDD):**
  1. Dominio (`models.py`, `exceptions.py`) y pruebas unitarias.
  2. Puertos y casos de uso (`register_customer`, `authenticate_user`, `resolve_identity`, `bootstrap_admin`, reglas de autorización) con dobles en memoria.
  3. Adaptadores criptográficos (`Argon2PasswordHasher`, `PyJWTTokenService`) y pruebas de longitud mínima de clave (32 bytes), claims obligatorios (`sub`, `role`, `iat`, `exp`) y protección de datos sensibles.
  4. Coordinación de infraestructura compartida (`config.py`, `database.py`, `alembic/env.py` con `DATABASE_URL` y `Base` común) y adaptación de `app/identity/adapters/outbound/persistence/models.py` + `mapper.py` + `user_repository.py`.
  5. Verificación del head vigente de Alembic (`508bfd71d702`) y nueva migración secuencial añadiendo `ck_users_role` e índice único parcial `uq_users_single_admin` sin reescribir migraciones existentes.
  6. Adaptadores HTTP (`schemas.py`, `router.py`, `dependencies.py`, `error_handlers.py`), `bootstrap_cli.py`, registro en `app/main.py`, actualización de arranque en `docker-compose.yml` y pruebas de integración/concurrencia/reinicio.

## 4. Estrategia de persistencia

### Reutilización del esquema existente (`users`)

Se reutiliza directamente la tabla `users` creada en `alembic/versions/000000000000_create_users_table.py` y el modelo `UserModel` en [models.py](../../app/identity/adapters/outbound/persistence/models.py), **sin reescribir migraciones existentes**:

- `id`: `UUID` (`PG_UUID(as_uuid=True)`), PK.
- `email`: `VARCHAR(255)`, `NOT NULL`, `UNIQUE` (`users_email_key`), almacenado normalizado (`strip().lower()`).
- `full_name`: `VARCHAR(255)`, `NULL` (conservado del esquema existente; permanece `None` en registro público).
- `hashed_password`: `VARCHAR(255)`, `NOT NULL` (mapeado desde `User.password_hash`).
- `role`: `VARCHAR(20)`, `NOT NULL`, valor por defecto `'CUSTOMER'`.
- `is_active`: `BOOLEAN`, `NOT NULL`, valor por defecto `true` (conservado y verificado en login y resolución de identidad).
- `created_at`: `TIMESTAMP WITH TIME ZONE`, `NOT NULL`, UTC.
- `updated_at`: `TIMESTAMP WITH TIME ZONE`, `NOT NULL`, UTC (ajustando en `UserModel` la factoría Python de `datetime.utcnow` a UTC consciente de zona horaria).

### Nueva migración requerida sobre el head `508bfd71d702`

Sin alterar `000000000000` ni `508bfd71d702`, se añadirá una migración secuencial desde `down_revision = '508bfd71d702'` con:

1. **Restricción de perfiles válidos (`ck_users_role`):** `CHECK (role IN ('ADMIN', 'CUSTOMER'))` sobre `users.role`.
2. **Índice único parcial para administrador (`uq_users_single_admin`):** índice único sobre `(role)` con condición `WHERE role = 'ADMIN'`, garantizando a nivel de motor PostgreSQL que exista **como máximo un usuario `ADMIN`** incluso bajo ejecuciones concurrentes con correos distintos.

*(Nota sobre `alembic.ini` y `requirements.txt`: actualmente `alembic.ini` define una URL fija y `requirements.txt` contiene `psycopg2-binary==2.9.10` añadido durante la integración de Orders junto a `psycopg[binary]>=3.2,<4`. Durante la consolidación de infraestructura común se configurará `alembic/env.py` para tomar `DATABASE_URL` desde entorno utilizando `Base.metadata` común).*

### Bootstrap `ADMIN` y sesiones

- **Sesiones y transacciones:** una `Session` SQLAlchemy por petición HTTP o ejecución del CLI desde `app/infrastructure/database.py`; toda operación de escritura confirma la transacción (`commit()`) antes de devolver una respuesta exitosa y ejecuta `rollback()` ante error no recuperado.
- **Ejecución explícita en Docker Compose:** `python -m app.identity.adapters.inbound.bootstrap_cli` ejecutado tras `alembic upgrade head` y antes del arranque de `uvicorn app.main:app`. Ante configuración incompleta, contraseña fuera de política o conflicto con `CUSTOMER`/`ADMIN` previo, termina con código distinto de `0` sin exponer credenciales en consola.

## 5. Estrategia de pruebas

Se seguirá TDD estricto (RED → GREEN → Refactor) con ejecución unitaria independiente de PostgreSQL (`tests/unit/identity/`) e integración contra PostgreSQL aislado (`tests/integration/identity/`).

### Capas de prueba

1. **Unitarias de dominio:** invariantes de `User`, `Role`, normalización de `email`, validación de contraseñas `15–128` caracteres, rechazo de contraseñas solo espacios y preservación exacta del contenido de la contraseña.
2. **Unitarias de casos de uso y contratos con dobles en memoria:** `RegisterCustomer`, `AuthenticateUser`, `BootstrapAdmin`, `ResolveAuthenticatedUser` y guardas de rol usando `FakeUserRepository`, `FakePasswordHasher` y `FakeTokenService`, incluyendo usuarios con `is_active=False`, discrepancia de rol, conflictos simulados de unicidad y protección de secretos.
3. **Unitarias de adaptadores criptográficos:** `Argon2PasswordHasher` y `PyJWTTokenService` verificando rechazo de clave con longitud `< 32` bytes, presencia obligatoria de claims `sub`, `role`, `iat`, `exp`, expiración, firma alterada y ausencia de datos sensibles en excepciones.
4. **Integración de persistencia PostgreSQL y recuperación transaccional:** `SqlAlchemyUserRepository` y `UserMapper` contra PostgreSQL aislado verificando mapeo `password_hash` ↔ `hashed_password`, atributos existentes (`full_name`, `is_active`, `updated_at`), restricción `ck_users_role`, índice único parcial `uq_users_single_admin`, recuperación mediante savepoint (`begin_nested()`) y rollback ante `IntegrityError` diferenciando conflicto de correo vs unicidad administrativa vs otros errores de BD, y **pruebas de concurrencia** (registros paralelos del mismo correo).
5. **Integración HTTP:** endpoints `POST /auth/register`, `POST /auth/token` y dependencias `get_current_user`, `require_admin`, `require_customer` con `TestClient` / `httpx` sobre PostgreSQL aislado, verificando formato `{"detail": ...}`, cabecera `WWW-Authenticate: Bearer`, rechazo de cuentas inactivas (`is_active=False`), rechazo de `ADMIN` en endpoints exclusivos de cliente, códigos `201`/`200`/`401`/`403`/`409`/`422`, devolución legítima del token únicamente en `POST /auth/token` y ausencia de exposición involuntaria de contraseñas, hashes, secretos o tokens en errores, logs y otras respuestas.
6. **Integración de bootstrap `ADMIN` y persistencia tras reinicio:** ejecuciones repetidas, preservación de contraseña al cambiar `ADMIN_PASSWORD`, conflicto con `CUSTOMER`, conflicto por cambio de `ADMIN_EMAIL` existiendo otro `ADMIN`, **intentos concurrentes de bootstrap con distintos correos administrativos**, configuración faltante y persistencia tras reinicio en Docker Compose.

### Trazabilidad entre criterios de aceptación y pruebas

| Criterio | Tipo de prueba prevista | Verificación principal |
| --- | --- | --- |
| **CA-ID-01** | Unitaria + Integración HTTP/BD | Registro `201`, `UUID`, email `strip().lower()`, contraseña `15–128` sin alterar, Argon2, `CUSTOMER`, sin hash en salida |
| **CA-ID-02** | Unitaria + Integración BD/HTTP/Concurrencia | Correo duplicado (secuencial o concurrente) → recuperación savepoint/rollback y `409 Conflict` |
| **CA-ID-03** | Unitaria + Integración HTTP | Email inválido o contraseña `< 15`, `> 128` o solo espacios → `422` sin persistir ni exponer contraseña |
| **CA-ID-04** | Integración HTTP | Campo `role` o extra en `/auth/register` → `422` (`extra="forbid"`) |
| **CA-ID-05** | Unitaria + Integración bootstrap | `ADMIN` creado post-migración con política `15–128`, Argon2 y `Role.ADMIN` |
| **CA-ID-06** | Unitaria + Integración bootstrap | Reejecución con `ADMIN` existente y cambio de `ADMIN_PASSWORD` → idempotente, sin sobrescribir |
| **CA-ID-07** | Unitaria + Integración bootstrap | `ADMIN_EMAIL` de `CUSTOMER` o existencia de otro `ADMIN` → fallo controlado sin elevar ni duplicar |
| **CA-ID-08** | Unitaria + Integración bootstrap | Variables faltantes o contraseña fuera de política → fallo controlado sin secretos en salida |
| **CA-ID-09** | Unitaria (JWT) + Integración HTTP | `/auth/token` (`username`/`password`) → `200`, JWT `HS256` (clave ≥ 32 bytes), claims `sub`, `role`, `iat`, `exp` |
| **CA-ID-10** | Unitaria + Integración HTTP | Correo inexistente o contraseña errónea → `401` uniforme (`detail`) + `WWW-Authenticate: Bearer` |
| **CA-ID-11** | Integración HTTP | Formulario OAuth2 incompleto → `422` sin emitir token ni exponer credenciales |
| **CA-ID-12** | Unitaria + Integración HTTP/BD | JWT válido + usuario existente activo y rol coincidente → `AuthenticatedUser(user_id, role)` |
| **CA-ID-13** | Unitaria (JWT) + Integración HTTP | Token ausente, malformado, sin `sub`/`role`/`iat`/`exp`, firma errónea o expirado → `401` + `WWW-Authenticate` |
| **CA-ID-14** | Unitaria + Integración HTTP/BD | `UUID` inexistente en BD o `role` discordante con el vigente → `401` + `WWW-Authenticate` |
| **CA-ID-15** | Unitaria + Integración HTTP | `CUSTOMER` en `require_admin` → `403`; `ADMIN` en `require_customer` → `403` |
| **CA-ID-16** | Unitaria + Integración HTTP | Suministro exclusivo de `AuthenticatedUser.user_id` verificado para control de propiedad |
| **CA-ID-17** | Integración BD + Reinicio Docker Compose | Hash Argon2 en `users.hashed_password`; usuarios y `ADMIN` persisten y autentican tras reiniciar |
| **CA-ID-18** | Unitaria + Inspección + Seguridad | Núcleo sin imports externos, clave JWT ≥ 32 bytes verificada, sin exposición de datos sensibles |
| **CA-ID-19** | Unitaria + Integración HTTP/BD | Usuario con `is_active=False` rechazado con `401` en `/auth/token` y en `get_current_user` |
| **CA-ID-20** | Integración BD + Concurrencia | Índice único parcial `uq_users_single_admin` y concurrencia de bootstrap con correos distintos sin duplicar `ADMIN` |

## 6. Dependencias con otros módulos

### Contratos aprobados por coordinación técnica (pendientes de integración en módulos consumidores)

- **Objeto de identidad:** `AuthenticatedUser(user_id: UUID, role: Role)` en `app/identity/domain/models.py`.
- **Dependencias HTTP exportadas en `app/identity/adapters/inbound/dependencies.py`:**
  - `get_current_user`: resuelve `AuthenticatedUser` (para lectura diferenciada por perfil en `GET /orders` / `GET /orders/{id}` o consultas autenticadas en Inventory).
  - `require_admin`: restringe a `Role.ADMIN` (operaciones administrativas de catálogo en Inventory `RF-05`, `RN-08`).
  - `require_customer`: restringe a `Role.CUSTOMER` (creación, adición de ítems y confirmación de pedidos propios en Orders `RF-07`, `RF-08`, `RF-10`, `RN-07`), garantizando que `ADMIN` pueda consultar pedidos del sistema (`RF-09`) sin adquirir permisos operativos de cliente.
- **Referencia persistente:** `users.id` (`UUID` PK) referenciada por `orders.customer_id`.
- **Formato común de errores y transaccionalidad:** respuestas de error mediante `detail` estándar de FastAPI; durante la integración de Orders e Inventory, la confirmación de pedidos y el descuento de stock compartirán una única sesión y transacción SQLAlchemy desde `app/infrastructure/`.

### Puntos en `Orders` con componentes simulados / acoplados y plan de sustitución en integración

Los siguientes puntos identificados en `app/orders/` permanecen sin modificar en esta etapa y serán sustituidos durante la fase de integración coordinada:

1. **Identidad simulada en [router.py](../../app/orders/adapters/inbound/http/router.py):** `get_current_user_id()` devuelve un `UUID` fijo (`550e8400-e29b-41d4-a716-446655440000`). En la integración se sustituirá por `require_customer` en `POST /orders`, `POST /orders/{order_id}/items` y `POST /orders/{order_id}/confirm`, y por `get_current_user` en `GET /orders/{order_id}` y `GET /orders`.
2. **Permiso de consulta administrativa en [use_cases.py](../../app/orders/application/use_cases.py):** `GetOrderUseCase` y `ListOrdersUseCase` actualmente solo filtran/validan `order.customer_id == user_id` y `list_by_customer(user_id)`. En la integración aceptarán `AuthenticatedUser` (o `user_id` y `role`) para permitir consultas del sistema a `Role.ADMIN` (**RF-09**) manteniendo restringidas al propietario las cuentas `Role.CUSTOMER` (**RN-07**).
3. **Inyección de repositorio simulado e inventario en memoria en [router.py](../../app/orders/adapters/inbound/http/router.py):** `_order_repo` usa `Mock(spec=OrderRepository)` por defecto y `_inventory_port` usa `InMemoryStockInventoryPort`. Se sustituirán por inyección vía `Depends` de la sesión SQLAlchemy compartida (`SqlAlchemyOrderRepository(session)`) y del adaptador real de Inventory compartiendo la misma transacción.
4. **Registro directo de router en [router.py](../../app/orders/adapters/inbound/http/router.py):** la llamada final `app.include_router(router)` acopla el módulo a `app.main`; se moverá al registro centralizado en `app/main.py`.
5. **Bases declarativas separadas y fechas naive en [models.py](../../app/orders/adapters/outbound/persistence/models.py) y [models.py](../../app/identity/adapters/outbound/persistence/models.py):** ambos modelos usan `Base(DeclarativeBase)` independientes y `datetime.utcnow`/`datetime.now` naive; se unificarán sobre la `Base` común de `app/infrastructure/` y marcas temporales UTC conscientes de zona horaria.

### Riesgos y actividades de integración pendientes

- **Refactorización coordinada de infraestructura común:** antes o al inicio de la integración final deberán consolidarse `app/infrastructure/config.py`, `app/infrastructure/database.py`, `alembic/env.py` (usando `DATABASE_URL` y metadata única) y `app/main.py`.
- **Sincronización con Inventory:** el módulo Inventory aún está pendiente de especificación e implementación; las dependencias `require_admin` y `get_current_user` de Identity se entregarán listas para su consumo cuando Gustavo implemente su adaptador HTTP.
- **Verificación en entorno real:** los workflows de CI previos fallaron en checkout y el arranque completo con Docker Compose (`alembic upgrade head` + `bootstrap_cli` + `uvicorn` + PostgreSQL 17) permanece pendiente de verificación local al completar la implementación.
