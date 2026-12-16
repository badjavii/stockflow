# Tareas: Identity & Access

Estado: aprobada para ejecución secuencial. Basado en [spec.md](spec.md) y [plan.md](plan.md). Responsable: Javier Otero (badjavii).

## Orden de ejecución y metodología

1. Ejecutar estrictamente en secuencia: **`T-ID-01` → `T-ID-02` → `T-ID-03` → `T-ID-04` → `T-ID-05`**.
2. Cada tarea sigue ciclos TDD verificables:
   - **RED:** escribir las pruebas del comportamiento y ejecutarlas comprobando el fallo esperado.
   - **GREEN:** implementar lo mínimo necesario aplicando la convención de documentación Python estilo Doxygen ([convenciones](../../docs/conventions.md)).
   - **REFACTOR:** mejorar claridad, cohesión o duplicación si corresponde sin alterar comportamiento.
   - **REGRESIÓN:** reejecutar las pruebas de la tarea y las previas del módulo antes de darla por verificada.
3. Las pruebas unitarias deben ejecutarse sin PostgreSQL ni Docker; las pruebas de integración deben usar una base PostgreSQL aislada.
4. No modificar todavía casos de uso, routers ni adaptadores simulados de Orders ni de Inventory.

---

## T-ID-01. Dominio y contratos

- [x] Completada

**Estado de ejecución:** Completada.

**Objetivo:** Establecer el núcleo puro de dominio de Identity & Access (`User`, `Role`, `AuthenticatedUser`, invariantes y excepciones) y los puertos pequeños de aplicación (`UserRepository`, `PasswordHasher`, `TokenService`), junto con los dobles en memoria y pruebas unitarias sin dependencias externas.

**Alcance y componentes involucrados:**
- `app/identity/domain/models.py`: enumeración `Role` (`ADMIN`, `CUSTOMER`), entidad `User` (`id`, `email`, `password_hash`, `role`, `created_at`, `is_active`, `full_name`, `updated_at`), objeto `AuthenticatedUser(user_id, role)` e invariantes de correo (`strip().lower()`, formato válido) y contraseña (`15` a `128` caracteres, sin modificar contenido ni aceptar solo espacios).
- `app/identity/domain/exceptions.py`: jerarquía acotada bajo `IdentityError` (`InvalidEmailError`, `InvalidPasswordError`, `EmailAlreadyExistsError`, `InvalidCredentialsError`, `InvalidTokenError`, `UserNotFoundError`, `InactiveUserError`, `RoleMismatchError`, `InsufficientPermissionsError`, `AdminBootstrapConfigError`, `AdminBootstrapConflictError`, `IdentityPersistenceError`).
- `app/identity/application/ports/user_repository.py`: protocolo `UserRepository` (`get_by_id`, `get_by_email`, `exists_by_role`, `add`).
- `app/identity/application/ports/password_hasher.py`: protocolo `PasswordHasher` (`hash`, `verify`).
- `app/identity/application/ports/token_service.py`: protocolo `TokenService` (`create_access_token`, `decode_access_token`) y `TokenPayload`.
- `tests/unit/identity/fakes.py` y `tests/unit/identity/test_domain.py`: dobles en memoria reutilizables y pruebas unitarias del dominio y contratos.

**Requisitos, reglas de negocio y criterios de aceptación asociados:**
- Requisitos: `RF-01`, `RF-02`, `RF-03`, `RF-04`, `RNF-06`, `RNF-07`, `RT-02`, `RT-03`, `RT-04`, `RT-06`.
- Reglas: `RN-ID-01`, `RN-ID-02`, `RN-ID-04`.
- Criterios: `CA-ID-01`, `CA-ID-03`, `CA-ID-12`, `CA-ID-16`, `CA-ID-18`.

**Dependencias respecto a otras tareas:** Ninguna (tarea base del módulo).

**Comportamientos que deberán probarse:**
- Creación válida de `User` con normalización `strip().lower()` en correo y preservación de `Role` exclusivo (`ADMIN` | `CUSTOMER`).
- Validación de contraseñas entre `15` y `128` caracteres preservando espacios internos o extremos si hay caracteres no blancos; rechazo de longitudes `< 15`, `> 128` o compuestas únicamente por espacios (`InvalidPasswordError`).
- Rechazo de correos con formato inválido o vacíos (`InvalidEmailError`).
- Inmutabilidad de `AuthenticatedUser(user_id, role)`.
- Ausencia de imports de FastAPI, SQLAlchemy, PyJWT o `pwdlib` en `app/identity/domain/` y `app/identity/application/ports/`.
- Coherencia de los dobles en memoria frente a los protocolos definidos.

**Resultado esperado:** Dominio y puertos puros implementados y documentados con estilo Doxygen, verificados mediante pruebas unitarias en memoria sin PostgreSQL.

**Criterios de verificación:**
- Ciclo TDD (RED → GREEN → REFACTOR → REGRESIÓN) ejecutado y registrado con `python -m pytest tests/unit/identity/test_domain.py -v`.
- Inspección de imports confirmando aislamiento del núcleo (`RNF-06`).

**Evidencia TDD:**
- **RED (inicial):** `.venv/bin/python -m pytest tests/unit/identity/ -v` → `21 failed, 2 passed in 0.17s` (fallos esperados sobre esqueletos iniciales).
- **GREEN (inicial):** `.venv/bin/python -m pytest tests/unit/identity/ -v` → `23 passed in 0.05s` tras implementar dominio, puertos y dobles.
- **REFACTOR:** extracción de `normalize_email()` y validación de `UUID`/`Role` en `TokenPayload.__post_init__()`.
- **RED (ajustes de revisión):** `.venv/bin/python -m pytest tests/unit/identity/ -v` → `11 failed, 23 passed in 0.18s` (9 casos negativos adicionales de sintaxis de correo, fechas naive/no-UTC en `created_at`/`updated_at`, UUID duplicado y segundo `ADMIN` en `FakeUserRepository`).
- **GREEN y REGRESIÓN final:** ajustes en `password_hasher.py` (terminología hashing), `user_repository.py` (`@exception` en `add`), `models.py` (`_validate_utc_datetime` y `_has_valid_email_syntax`) y `fakes.py` (`IdentityPersistenceError` por UUID duplicado y `AdminBootstrapConflictError` por segundo `ADMIN`). Ejecución: `.venv/bin/python -m pytest tests/unit/identity/ -v` → `34 passed in 0.05s`; regresión completa `.venv/bin/python -m pytest -v` → `117 passed, 7 warnings in 1.08s` (`1` bootstrap + `34` Identity + `82` Orders; `0` fallos). Pendiente de commit tras auditoría.

---

## T-ID-02. Infraestructura y persistencia

- [x] Completada

**Estado de ejecución:** Completada.

**Objetivo:** Consolidar la infraestructura compartida de configuración, sesiones SQLAlchemy y Alembic, adaptar el `UserModel` existente de la tabla `users`, implementar el mapper y repositorio PostgreSQL con recuperación transaccional por savepoints ante `IntegrityError`, y crear la nueva migración de restricciones e índice único parcial de `ADMIN` sin reescribir migraciones previas.

**Alcance y componentes involucrados:**
- `app/infrastructure/config.py`: configuración centralizada con `pydantic-settings` (`DATABASE_URL`, `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_EXPIRE_MINUTES`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`), validando que `JWT_SECRET_KEY` tenga al menos `32` bytes de longitud (sin presentarlo como medición de entropía).
- `app/infrastructure/database.py`: `Engine`, `Base` declarativa común y factoría de sesiones SQLAlchemy por unidad de ejecución, con confirmación transaccional (`commit()`) explícita en el límite operativo antes de devolver éxito en escritura y `rollback()` ante fallo.
- `app/identity/adapters/outbound/persistence/models.py`: adaptación de `UserModel` existente (`users`: `id`, `email`, `full_name`, `hashed_password`, `role`, `is_active`, `created_at`, `updated_at`) sobre la `Base` común y marcas temporales UTC conscientes de zona horaria.
- `app/identity/adapters/outbound/persistence/mapper.py`: conversión explícita `User` (`password_hash`) ↔ `UserModel` (`hashed_password`) conservando `full_name`, `is_active` y `updated_at`.
- `app/identity/adapters/outbound/persistence/user_repository.py`: `SqlAlchemyUserRepository` implementando `UserRepository` sin `commit()` independientes, usando `session.begin_nested()` (savepoints) en `add()` para diferenciar conflicto de correo (`EmailAlreadyExistsError`), conflicto de índice único parcial de `ADMIN` (`AdminBootstrapConflictError`) y otros errores de persistencia (`IdentityPersistenceError`).
- `alembic/env.py` y `alembic.ini`: configurar Alembic mediante `DATABASE_URL` del entorno y `Base.metadata` común manteniendo un único entorno de migraciones.
- `alembic/versions/<rev>_add_users_constraints.py`: previa comprobación del head vigente (`508bfd71d702`, sin reescribir `000000000000` ni `508bfd71d702`), añadir `ck_users_role` (`CHECK (role IN ('ADMIN', 'CUSTOMER'))`) e índice único parcial `uq_users_single_admin` (`WHERE role = 'ADMIN'`).
- `tests/integration/identity/conftest.py` y `tests/integration/identity/test_user_repository.py`: pruebas de integración y concurrencia contra PostgreSQL aislado (sin modificar casos de uso ni mocks de Orders).

**Requisitos, reglas de negocio y criterios de aceptación asociados:**
- Requisitos: `RF-01`, `RF-02`, `RF-ID-01`, `RF-ID-02`, `RNF-05`, `RNF-08`, `RNF-ID-01`, `RT-02`, `RT-04`, `RT-06`.
- Reglas: `RN-ID-02`, `RN-ID-03`, `RN-ID-04`.
- Criterios: `CA-ID-02`, `CA-ID-05`, `CA-ID-06`, `CA-ID-07`, `CA-ID-17`, `CA-ID-20`.

**Dependencias respecto a otras tareas:** `T-ID-01`.

**Comportamientos que deberán probarse:**
- Comprobación del head vigente de Alembic (`alembic heads` / `alembic current`) y aplicación limpia de migraciones (`upgrade` / `downgrade`) sobre PostgreSQL aislado.
- Persistencia y recuperación de `User` por `id` y `email`, preservando `password_hash` ↔ `hashed_password`, `full_name`, `is_active`, `created_at` y `updated_at` UTC.
- Rechazo en BD de roles distintos a `ADMIN`/`CUSTOMER` (`ck_users_role`) y de un segundo `ADMIN` (`uq_users_single_admin`).
- Recuperación mediante savepoint ante `IntegrityError` diferenciando correo duplicado, unicidad de `ADMIN` y otros fallos de integridad (p. ej. `NOT NULL` / `CHECK`) sin corromper la sesión externa ni realizar `commit()` dentro del repositorio.
- Concurrencia en PostgreSQL al insertar simultáneamente correos duplicados o múltiples `ADMIN`.

**Resultado esperado:** Persistencia PostgreSQL, migración incremental verificada desde el head `508bfd71d702` e infraestructura compartida lista para casos de uso y adaptadores, sin alterar Orders ni Inventory.

**Criterios de verificación:**
- Verificación de `alembic heads` e historial lineal (`000000000000` → `508bfd71d702` → nueva revisión).
- Ciclo TDD ejecutado y verificado con `python -m pytest tests/integration/identity/test_user_repository.py -v` sobre PostgreSQL aislado y regresión de `tests/unit/identity/`.

**Evidencia TDD:**
- **RED (configuración, modelo y mapper):** `.venv/bin/python -m pytest tests/unit/identity/test_config.py tests/unit/identity/test_persistence_mapper.py -v` → `8 failed, 1 passed in 0.54s`.
- **GREEN (configuración, modelo y mapper):** ajuste intermedio tras detectar exposición de `input_value` en `ValidationError` (corregido mediante `hide_input_in_errors=True` en `SettingsConfigDict`) → `9 passed in 0.52s`.
- **RED (repositorio y transacciones):** `.venv/bin/python -m pytest tests/unit/identity/test_user_repository_unit.py -v` → `2 failed, 1 passed in 0.26s`.
- **GREEN (unitario completo T-ID-02):** `.venv/bin/python -m pytest tests/unit/identity/ -v` → `46 passed in 0.46s`.
- **Migraciones Alembic (PostgreSQL 17 aislado):** verificación previa `.venv/bin/python -m alembic heads` → `508bfd71d702 (head)`; creación de `alembic/versions/b21ee5d4c351_add_users_constraints.py` (`ck_users_role` y `uq_users_single_admin`); `alembic upgrade head`, `alembic check` (`No new upgrade operations detected.`), `alembic downgrade 508bfd71d702` y `alembic upgrade head` exitosos sin afectar tablas de Orders.
- **Integración PostgreSQL 17 y concurrencia:** `TEST_DATABASE_URL=... .venv/bin/python -m pytest tests/integration/identity/ -v` → `9 passed in 0.42s` (tras sustituir `tometadata()` por `to_metadata()` en `alembic/env.py` eliminando avisos).
- **RED (ajustes de auditoría):** `.venv/bin/python -m pytest tests/unit/identity/ -v` → `18 failed, 49 passed in 1.18s` (`DatabaseSettings` sin secretos JWT/ADMIN, validación estructural de `DATABASE_URL`, `hide_parameters=True`, clasificación estricta por `SQLSTATE`/`constraint_name` sin `__cause__`, `resolve_authorized_test_database_url` y precedencia de `sqlalchemy.url` en Alembic).
- **GREEN y verificación en PostgreSQL 17 tras auditoría:** `.venv/bin/python -m pytest tests/unit/identity/ -v` → `67 passed in 1.45s` (incluyendo importación en subproceso limpio sin `importlib.reload`); `alembic upgrade head`, `alembic check` (`No new upgrade operations detected.`), `alembic downgrade 508bfd71d702` y `alembic upgrade head` ejecutados sin `JWT_SECRET_KEY` ni `ADMIN_*`; con `TEST_DATABASE_URL` y `TEST_DATABASE_ISOLATED=1` y `DATABASE_URL` apuntando a otra URL (`stockflow-pg17-test`) → `160 passed, 7 warnings in 1.85s` (`10` integración Identity + `1` bootstrap + `67` unitarias Identity + `82` Orders).
- **REGRESIÓN:** `.venv/bin/python -m pytest tests/unit/ -v` → `149 passed, 7 warnings in 1.65s`; con `DATABASE_URL` sin `TEST_DATABASE_URL` (`.venv/bin/python -m pytest -v`) → `150 passed, 10 skipped, 7 warnings in 1.60s` sin tocar datos de desarrollo. Contenedor temporal `stockflow-pg17-test` detenido y eliminado; pendiente de commit tras auditoría.

---

## T-ID-03. Registro e inicialización

- [x] Completada

**Estado de ejecución:** Completada. Verificada con pruebas unitarias e integración en PostgreSQL 17 temporal aislado y regresión completa de la suite.

**Objetivo:** Implementar el adaptador de hashing Argon2, los casos de uso `RegisterCustomer` y `BootstrapAdmin` y el procedimiento explícito de inicialización administrativa posterior a migraciones, asegurando registro exclusivo `CUSTOMER`, unicidad de correo e idempotencia y seguridad ante concurrencia en el bootstrap.

**Alcance y componentes involucrados:**
- `app/identity/adapters/outbound/argon2_hasher.py`: `Argon2PasswordHasher` usando `pwdlib[argon2]` (`PasswordHash.recommended()`).
- `app/identity/application/register_customer.py`: caso de uso `RegisterCustomer` (normaliza email, valida política `15–128`, hashea contraseña sin alterar contenido, asigna `UUID`, `Role.CUSTOMER`, `is_active=True`, timestamps UTC y persiste vía `UserRepository`).
- `app/identity/application/bootstrap_admin.py`: caso de uso `BootstrapAdmin` (valida `ADMIN_EMAIL` y `ADMIN_PASSWORD` con política `15–128`, crea `ADMIN` si no existe, es idempotente si ya existe ese `ADMIN` sin restablecer contraseña, falla si `ADMIN_EMAIL` pertenece a un `CUSTOMER` o si ya existe otro `ADMIN` con correo distinto, y recupera colisiones concurrentes mediante reconsulta controlada).
- `app/identity/adapters/inbound/bootstrap_cli.py`: comando CLI explícito ejecutado tras las migraciones y previo al arranque normal de la API, confirmando la transacción antes de salir con éxito (`0`) o haciendo `rollback()` y saliendo con código distinto de `0` sin exponer secretos.
- `tests/unit/identity/test_argon2_hasher.py`, `tests/unit/identity/test_register_customer.py`, `tests/unit/identity/test_bootstrap_admin.py` y `tests/integration/identity/test_bootstrap_admin_integration.py`.

**Requisitos, reglas de negocio y criterios de aceptación asociados:**
- Requisitos: `RF-01`, `RF-02`, `RF-ID-01`, `RF-ID-02`, `RNF-01`, `RNF-07`, `RNF-09`, `RNF-ID-01`, `RT-02`, `RT-03`, `RT-06`.
- Reglas: `RN-ID-01`, `RN-ID-02`, `RN-ID-03`, `RN-ID-04`.
- Criterios: `CA-ID-01`, `CA-ID-02`, `CA-ID-03`, `CA-ID-05`, `CA-ID-06`, `CA-ID-07`, `CA-ID-08`, `CA-ID-17`, `CA-ID-18`, `CA-ID-20`.

**Dependencias respecto a otras tareas:** `T-ID-01` (pruebas unitarias) y `T-ID-02` (pruebas de integración y bootstrap CLI).

**Comportamientos que deberán probarse:**
- Hashing y verificación con `Argon2PasswordHasher` (el hash almacenado difiere de la contraseña en texto plano y valida exactamente el contenido original).
- `RegisterCustomer` asigna `Role.CUSTOMER` fijo, normaliza correo y rechaza correos duplicados (`EmailAlreadyExistsError`) y contraseñas inválidas (`InvalidPasswordError`).
- `BootstrapAdmin` crea `ADMIN` inicial; en ejecuciones repetidas mantiene `UUID` y contraseña previa aunque cambie `ADMIN_PASSWORD`.
- `BootstrapAdmin` falla con `AdminBootstrapConflictError` si `ADMIN_EMAIL` pertenece a un `CUSTOMER` o si ya existe otro `ADMIN` con distinto correo, y con `AdminBootstrapConfigError` si faltan variables o `ADMIN_PASSWORD` incumple `15–128` caracteres.
- Bootstrap concurrente (incluyendo intentos simultáneos con correos administrativos distintos) garantiza como máximo un `ADMIN` en PostgreSQL sin exposición de `ADMIN_PASSWORD` en errores ni logs.

**Resultado esperado:** Registro de clientes y bootstrap administrativo idempotente implementados con estilo Doxygen, verificados en memoria y en PostgreSQL aislado.

**Criterios de verificación:**
- Ciclo TDD ejecutado para unitarias (`tests/unit/identity/`) sin PostgreSQL e integración (`tests/integration/identity/test_bootstrap_admin_integration.py`) con PostgreSQL aislado, más regresión de tareas previas.

**Evidencia TDD:**
- **RED:** Tras crear esqueletos mínimos (`NotImplementedError`), las pruebas en `tests/unit/identity/test_argon2_hasher.py`, `tests/unit/identity/test_register_customer.py`, `tests/unit/identity/test_bootstrap_admin.py` y `tests/unit/identity/test_test_db_isolation.py` fallaron según lo esperado: `.venv/bin/python -m pytest tests/unit/identity/test_argon2_hasher.py tests/unit/identity/test_register_customer.py tests/unit/identity/test_bootstrap_admin.py tests/unit/identity/test_test_db_isolation.py -v` -> `29 failed, 12 passed in 0.73s` (12 aprobadas correspondieron a las pruebas previas de aislamiento de BD de `test_test_db_isolation.py`).
- **GREEN (unitarias):** Implementados `Argon2PasswordHasher`, `RegisterCustomer`, `BootstrapAdmin`, `BootstrapAdminResult`, `run_bootstrap` (`bootstrap_cli.py`) y el marcador único de aislamiento `TEST_DATABASE_MARKER` (`tests/integration/identity/isolation.py` y `conftest.py`). Ejecución de `.venv/bin/python -m pytest tests/unit/identity/ -v` -> `98 passed in 1.34s`.
- **GREEN (integración PostgreSQL 17 aislado):** Con instancia temporal y desechable `stockflow-pg17-test` marcada en `pg_database` con `TEST_DATABASE_MARKER`: `TEST_DATABASE_URL=... TEST_DATABASE_ISOLATED=1 TEST_DATABASE_MARKER=... .venv/bin/python -m pytest tests/integration/identity/ -v` -> `16 passed in 1.90s` (cubre persistencia real, idempotencia de bootstrap, conservación de credenciales/UUID, rechazo de colisión con `CUSTOMER`, segundo `ADMIN`, `ADMIN` inactivo, concurrencia simultánea con igual y distinto correo, commit/rollback en `bootstrap_cli` y verificación del marcador temporal antes de `upgrade`/`TRUNCATE`).
- **REFACTOR y REGRESIÓN:** Se refinó el encadenamiento de `InvalidEmailError` (`from None`) en `bootstrap_admin.py` y se extendió la verificación de independencia del núcleo a `app/identity/application` en `test_domain.py`. Regresión inicial:
  - `.venv/bin/python -m pytest tests/unit/ -v` -> `180 passed, 7 warnings in 2.08s` (`98` de Identity + `82` de Orders; los 7 warnings son preexistentes en `app/orders/` y `TestClient`).
  - `.venv/bin/python -m pytest -v` (sin `TEST_DATABASE_URL`) -> `181 passed, 16 skipped, 7 warnings in 2.10s`.
  - `.venv/bin/python -m pytest -v` (con PostgreSQL 17 temporal y `TEST_DATABASE_MARKER`) -> `197 passed, 7 warnings in 3.67s`.
- **REVISIÓN POST-AUDITORÍA (TDD carrera `get_by_email` / `exists_by_role` y concurrencia de `RegisterCustomer`):**
  - **RED:** Pruebas deterministas añadidas en `tests/unit/identity/test_bootstrap_admin.py` (creación concurrente de `ADMIN` activo e inactivo entre `get_by_email` y `exists_by_role(Role.ADMIN)`) y prueba de registro concurrente de clientes en `tests/integration/identity/test_bootstrap_admin_integration.py`. Ejecución RED: `.venv/bin/python -m pytest tests/unit/identity/test_bootstrap_admin.py -v` -> `2 failed, 15 passed in 0.41s`.
  - **GREEN (corrección):** Reconsulta de `get_by_email` en `BootstrapAdmin.execute` cuando `exists_by_role(Role.ADMIN)` retorna verdadero antes de lanzar `AdminBootstrapConflictError`, conservando savepoints, rechazo sin modificaciones de `ADMIN` inactivo y distinción de colisión con `CUSTOMER` u otro `ADMIN`. Verificación: `.venv/bin/python -m pytest tests/unit/identity/test_bootstrap_admin.py -v` -> `17 passed in 0.44s`; `.venv/bin/python -m pytest tests/unit/identity/ -v` -> `100 passed in 1.52s`; `.venv/bin/python -m pytest tests/unit/ -v` -> `182 passed, 7 warnings in 2.46s`.
  - **INTEGRACIÓN Y REGRESIÓN FINAL:** Con contenedor PostgreSQL 17 temporal aislado y marcador `TEST_DATABASE_MARKER` (`5514261a-8f68-4f95-9460-d9b81c21e178`), `.venv/bin/python -m pytest tests/integration/identity/ -v` -> `17 passed in 2.25s`; `.venv/bin/python -m pytest -v` (con PostgreSQL 17 temporal aislado) -> `200 passed, 7 warnings in 4.12s`; `.venv/bin/python -m pytest -v` (sin `TEST_DATABASE_URL`, tras detener la instancia temporal) -> `183 passed, 17 skipped, 7 warnings in 2.53s`.

---

## T-ID-04. Autenticación y autorización

- [x] Completada

**Estado de ejecución:** Completada. Verificada con pruebas unitarias reales de PyJWT/Argon2 y regresión completa sin PostgreSQL.

**Objetivo:** Implementar el adaptador JWT (`PyJWTTokenService`), los casos de uso `AuthenticateUser` y `ResolveAuthenticatedUser` y las reglas de autorización por perfil (`ADMIN` vs `CUSTOMER`), validando existencia, estado activo (`is_active=True`) y perfil vigente del usuario.

**Alcance y componentes involucrados:**
- `app/identity/adapters/outbound/jwt_token_service.py`: `PyJWTTokenService` con `PyJWT` (`HS256`), longitud mínima de clave de `32` bytes (verificación de longitud, sin presentarla como medición de entropía), TTL configurable (`60` min por defecto) y claims obligatorios `sub`, `role`, `iat` y `exp`.
- `app/identity/application/authenticate_user.py`: caso de uso `AuthenticateUser` (normaliza correo, valida credenciales contra Argon2, rechaza cuentas con `is_active=False`, lanza `InvalidCredentialsError` uniforme ante correo inexistente, contraseña incorrecta o cuenta inactiva, y emite JWT).
- `app/identity/application/resolve_identity.py`: caso de uso `ResolveAuthenticatedUser` (decodifica y valida firma/expiración/claims obligatorios, consulta `UserRepository.get_by_id`, rechaza usuario inexistente, inactivo o con rol discordante, y retorna `AuthenticatedUser(user_id, role)`).
- `app/identity/application/authorization.py`: reglas acotadas para exigir rol específico (`ADMIN` o `CUSTOMER`), separando permisos administrativos de los exclusivos de cliente.
- `tests/unit/identity/test_jwt_token_service.py`, `tests/unit/identity/test_authenticate_user.py`, `tests/unit/identity/test_resolve_identity.py` y `tests/unit/identity/test_authorization.py`.

**Requisitos, reglas de negocio y criterios de aceptación asociados:**
- Requisitos: `RF-03`, `RF-04`, `RF-ID-03`, `RF-ID-04`, `RF-ID-05`, `RNF-02`, `RNF-06`, `RNF-07`, `RNF-09`, `RN-07`, `RN-08`, `RT-03`, `RT-06`.
- Reglas: `RN-ID-04`, `RN-ID-05`, `RN-ID-06`, `RN-ID-07`.
- Criterios: `CA-ID-09`, `CA-ID-10`, `CA-ID-12`, `CA-ID-13`, `CA-ID-14`, `CA-ID-15`, `CA-ID-16`, `CA-ID-18`, `CA-ID-19`.

**Dependencias respecto a otras tareas:** `T-ID-01` (núcleo/puertos) y `T-ID-03` (adaptador Argon2 para integración).

**Comportamientos que deberán probarse:**
- Rechazo en `PyJWTTokenService` de claves menores de `32` bytes; emisión y decodificación `HS256` verificando presencia obligatoria de `sub`, `role`, `iat` y `exp`.
- Rechazo de tokens manipulados, con algoritmo distinto, sin alguno de los claims obligatorios (`sub`, `role`, `iat`, `exp`) o con `exp` expirado (`InvalidTokenError`).
- `AuthenticateUser` devuelve token para usuarios activos válidos y rechaza uniformemente correo inexistente, contraseña incorrecta y `is_active=False` (`InvalidCredentialsError`).
- `ResolveAuthenticatedUser` rechaza tokens válidos cuando el `UUID` no existe (`UserNotFoundError`), `is_active=False` (`InactiveUserError`) o el rol en BD difiere del claim `role` (`RoleMismatchError`).
- Autorización diferencia `ADMIN` de `CUSTOMER`: `CUSTOMER` no supera la guarda administrativa y `ADMIN` no supera la guarda exclusiva de cliente (`InsufficientPermissionsError`).

**Resultado esperado:** Autenticación JWT, validación de vigencia en persistencia y autorización por perfil implementadas con estilo Doxygen y cubiertas por pruebas unitarias sin PostgreSQL.

**Criterios de verificación:**
- Ciclo TDD ejecutado con `python -m pytest tests/unit/identity/ -v` sin requerir PostgreSQL y regresión completa de `T-ID-01` a `T-ID-03`.

**Evidencia TDD:**
- **RED:** Tras crear los esqueletos mínimos (`NotImplementedError`), las pruebas unitarias en `tests/unit/identity/test_jwt_token_service.py`, `tests/unit/identity/test_authenticate_user.py`, `tests/unit/identity/test_resolve_identity.py` y `tests/unit/identity/test_authorization.py` fallaron según lo previsto: `.venv/bin/python -m pytest tests/unit/identity/test_jwt_token_service.py tests/unit/identity/test_authenticate_user.py tests/unit/identity/test_resolve_identity.py tests/unit/identity/test_authorization.py -v` -> `38 failed in 0.34s`.
- **GREEN:** Implementados `PyJWTTokenService` (`HS256`, clave mínima de `32` bytes, claims obligatorios `sub`, `role`, `iat`, `exp`, rechazo sin exponer secreto ni token), `AuthenticateUser` (normalización de correo, preservación exacta de contraseña, verificación dummy sintética sin llamar a `hash()` cuando el usuario no existe, rechazo uniforme con `InvalidCredentialsError` y propagación de errores inesperados), `ResolveAuthenticatedUser` (`UserNotFoundError`, `InactiveUserError`, `RoleMismatchError`, retorno exclusivo de `AuthenticatedUser`) y `authorization.py` (`authorize_role`, `ensure_admin`, `ensure_customer` sin herencia implícita de `ADMIN` sobre `CUSTOMER`). Ejecución: `.venv/bin/python -m pytest tests/unit/identity/test_jwt_token_service.py tests/unit/identity/test_authenticate_user.py tests/unit/identity/test_resolve_identity.py tests/unit/identity/test_authorization.py -v` -> `38 passed, 1 warning in 0.68s`.
- **REFACTOR y REGRESIÓN:** Se eliminó el `InsecureKeyLengthWarning` en el caso de algoritmo `HS384` usando una clave sintética de 48 bytes en la prueba correspondiente, y se añadió la validación y caso de prueba para `iat` futuro (`iat > now_ts`). Verificación inicial:
  - `.venv/bin/python -m pytest tests/unit/identity/test_jwt_token_service.py tests/unit/identity/test_authenticate_user.py tests/unit/identity/test_resolve_identity.py tests/unit/identity/test_authorization.py -v` -> `39 passed in 0.59s`.
  - `.venv/bin/python -m pytest tests/unit/identity/ -v` -> `139 passed in 2.03s` (incluye verificación de independencia de `app/identity/domain` y `app/identity/application`).
  - `.venv/bin/python -m pytest tests/unit/ -v` -> `221 passed, 7 warnings in 2.36s` (`139` de Identity + `82` de Orders; los 7 warnings son preexistentes en `app/orders/` y `TestClient`).
  - `.venv/bin/python -m pytest -v` (sin `TEST_DATABASE_URL`) -> `222 passed, 17 skipped, 7 warnings in 2.75s` (las 17 omitidas corresponden a las pruebas de integración de `T-ID-02` y `T-ID-03` que requieren instancia PostgreSQL 17 temporal con `TEST_DATABASE_MARKER`).
- **AJUSTES DEFENSIVOS POST-AUDITORÍA (`T-ID-04`):**
  - **RED:** Se añadieron casos en `tests/unit/identity/test_jwt_token_service.py` (claims `iat`/`exp` con `10**400` produciendo `OverflowError`, `NaN`/`±inf`, cadenas/listas/diccionarios/`None` y prueba determinista de reloj inyectado frente a validaciones activas de PyJWT) y en `tests/unit/identity/test_authenticate_user.py` (validez del hash Argon2id sintético e imposibilidad de autenticar usuarios inexistentes). Ejecución RED: `.venv/bin/python -m pytest tests/unit/identity/test_jwt_token_service.py tests/unit/identity/test_authenticate_user.py -v` -> `1 failed, 45 passed in 0.92s` (`OverflowError` no capturado en `exp=10**400`).
  - **GREEN y REGRESIÓN FINAL:** Se capturó `OverflowError` en `_parse_numeric_date`, `decode_access_token` y validación de `expire_minutes` en `__init__` traduciéndolo a `InvalidTokenError`/`ValueError`, y se documentó la interacción del reloj inyectable con `verify_exp`/`verify_iat` de PyJWT. Resultados finales:
    - `.venv/bin/python -m pytest tests/unit/identity/test_jwt_token_service.py tests/unit/identity/test_authenticate_user.py -v` -> `46 passed in 0.79s`.
    - `.venv/bin/python -m pytest tests/unit/identity/ -v` -> `154 passed in 2.31s`.
    - `.venv/bin/python -m pytest tests/unit/ -v` -> `236 passed, 7 warnings in 2.78s`.
    - `.venv/bin/python -m pytest -v` (sin `TEST_DATABASE_URL`) -> `237 passed, 17 skipped, 7 warnings in 2.65s`.

---

## T-ID-05. Integración y verificación

- [x] Completada

**Estado de ejecución:** Completada. Verificada con pruebas HTTP sobre FastAPI `TestClient` + PostgreSQL 17 aislado, verificación real de arranque y persistencia tras reinicio en Docker Compose (`stockflow-id-verify`), comprobación de Alembic y regresión completa de la suite.

**Objetivo:** Exponer la API HTTP de Identity (`POST /auth/register`, `POST /auth/token`), proveer las dependencias consumibles por otros módulos (`get_current_user`, `require_admin`, `require_customer`), registrar centralizadamente el router en `app/main.py`, configurar la secuencia de arranque en Docker Compose y verificar todo el módulo end-to-end mediante pruebas HTTP, de seguridad, de reinicio y regresión.

**Alcance y componentes involucrados:**
- `app/identity/adapters/inbound/schemas.py`: esquemas Pydantic estrictos (`ConfigDict(extra="forbid")`) para registro y token OAuth2; respuesta de registro sin contraseña ni hash; respuesta de token retornando legítimamente `access_token` y `token_type`.
- `app/identity/adapters/inbound/dependencies.py`: `OAuth2PasswordBearer(tokenUrl="/auth/token")`, `get_current_user`, `require_admin` y `require_customer` exportables para Inventory y Orders.
- `app/identity/adapters/inbound/error_handlers.py`: mapeo de excepciones al formato estándar `{"detail": ...}` (`401` con `WWW-Authenticate: Bearer`, `403`, `409`, `422`), impidiendo exposición involuntaria de contraseñas, hashes, secretos o tokens en errores y logs.
- `app/identity/adapters/inbound/router.py`: `POST /auth/register` (`201`) y `POST /auth/token` (`200`), confirmando la transacción (`commit()`) antes de devolver la respuesta exitosa de `POST /auth/register`.
- `app/main.py`: registro centralizado del router de Identity (manteniendo intacto `/health` y sin modificar todavía `app/orders/`).
- `docker-compose.yml` / script de arranque del servicio `api`: secuencia `alembic upgrade head` → `python -m app.identity.adapters.inbound.bootstrap_cli` → `uvicorn app.main:app`.
- `tests/integration/identity/test_auth_http.py` y `tests/integration/identity/test_compose_persistence.py` (o verificación documentada de reinicio): pruebas HTTP completas contra PostgreSQL aislado, seguridad de datos sensibles, persistencia tras reinicio y regresión general.

**Requisitos, reglas de negocio y criterios de aceptación asociados:**
- Requisitos: `RF-01`..`RF-04`, `RF-ID-01`..`RF-ID-05`, `RNF-01`, `RNF-02`, `RNF-05`..`RNF-10`, `RNF-ID-01`, `RT-01`..`RT-07`.
- Reglas: `RN-07`, `RN-08`, `RN-ID-01`..`RN-ID-07`.
- Criterios: cobertura integral de `CA-ID-01` a `CA-ID-20` (especialmente `CA-ID-04`, `CA-ID-11`, `CA-ID-15`, `CA-ID-16`, `CA-ID-17`, `CA-ID-18`, `CA-ID-19`, `CA-ID-20`).

**Dependencias respecto a otras tareas:** `T-ID-01`, `T-ID-02`, `T-ID-03`, `T-ID-04`.

**Comportamientos que deberán probarse:**
- `POST /auth/register`: `201` con datos visibles tras `commit()`, `409` ante correo duplicado, `422` ante contraseña `< 15`/`> 128`/solo espacios o campo `role`/`extra` (`extra="forbid"`).
- `POST /auth/token`: `200` con `access_token` JWT válido (`sub`, `role`, `iat`, `exp`), `401` uniforme + `WWW-Authenticate: Bearer` ante credenciales inválidas o usuario inactivo (`is_active=False`), `422` ante formulario incompleto.
- Dependencias `get_current_user`, `require_admin` y `require_customer` en endpoints de prueba protegidos: rechazo `401` sin token/expirado/firma inválida/claims faltantes/usuario inexistente/inactivo/perfil discordante, rechazo `403` entre perfiles (`CUSTOMER` en `require_admin` y `ADMIN` en `require_customer`), y entrega confiable de `AuthenticatedUser.user_id`.
- Protección de datos sensibles: los errores `422`/`401`/`409` y trazas no exponen contraseñas, hashes, `JWT_SECRET_KEY` ni tokens; los tokens solo aparecen legítimamente en `200` de `POST /auth/token`.
- Persistencia tras reinicio en Docker Compose (`alembic upgrade head` + `bootstrap_cli` + reinicio de contenedores conservando `ADMIN` y clientes sin duplicación) y regresión completa de la suite (`python -m pytest -v`).

**Resultado esperado:** Módulo Identity & Access funcional de extremo a extremo, documentado con estilo Doxygen, verificable en Docker Compose y con dependencias listas para la integración posterior con Orders e Inventory.

**Criterios de verificación:**
- Ejecución completa de `python -m pytest tests/unit/identity/ tests/integration/identity/ -v` y regresión total de pruebas existentes (`python -m pytest -v`).
- Arranque y prueba de persistencia tras reinicio con `docker compose up --build -d` y `docker compose restart`.

**Evidencia TDD:**
- **RED:** Tras crear los esqueletos HTTP iniciales (`schemas.py`, `error_handlers.py`, `dependencies.py`, `router.py` y `create_app()` en `app/main.py`) y la suite [test_auth_http.py](../../tests/integration/identity/test_auth_http.py) contra PostgreSQL 17 temporal marcado con `TEST_DATABASE_MARKER` (`28055414-8f07-4853-b393-844c99a0a5f0`), las 14 pruebas HTTP fallaron según lo esperado: `.venv/bin/python -m pytest tests/integration/identity/test_auth_http.py -v` -> `14 failed, 1 warning in 1.50s`.
- **GREEN HTTP y regresión inicial:** Implementados `schemas.py`, `error_handlers.py` (traducción estándar `detail`, `WWW-Authenticate: Bearer` en `401`, sanitización estricta de `RequestValidationError` omitiendo `input`/`ctx`/nombres cliente en `extra_forbidden`, HTTP `500` genérico), `dependencies.py` (`OAuth2PasswordBearer`, `Settings` y `Engine` únicos por `app.state`, `Session` aislada por petición, `get_current_user`, `require_admin`, `require_customer`), `router.py` (`POST /auth/register` confirmando `commit()` previo a `201`, `POST /auth/token` con `Cache-Control: no-store` y `Pragma: no-cache`), `app/main.py` (`lifespan` + router + `/health`), `app/infrastructure/wait_for_db.py`, `docker-compose.yml` y `.env.example`:
  - `.venv/bin/python -m pytest tests/integration/identity/test_auth_http.py -v` (PostgreSQL 17 aislado) -> `14 passed, 1 warning in 2.19s`.
  - `.venv/bin/python -m pytest tests/unit/identity/ tests/integration/identity/ -v` (PostgreSQL 17 aislado) -> `185 passed, 1 warning in 7.27s`.
  - `.venv/bin/python -m pytest -v` (suite completa con PostgreSQL 17 aislado) -> `268 passed, 7 warnings in 6.73s` (`185` de Identity + `82` de Orders + `1` de `/health`).
  - `.venv/bin/alembic heads` -> `b21ee5d4c351 (head)`; `.venv/bin/alembic check` (sobre PostgreSQL 17 migrado) -> `No new upgrade operations detected.`
- **Verificación real Docker Compose y persistencia tras reinicio (`stockflow-id-verify`):** Con entorno separado (`docker compose -p stockflow-id-verify --env-file /tmp/stockflow-compose-verify.env up --build -d --wait db api`), puerto `18000`, volumen dedicado y clave JWT aleatoria:
  - Arranque inicial ejecutó `wait_for_db`, `alembic upgrade head` (`000000000000 -> 508bfd71d702 -> b21ee5d4c351`), `bootstrap_cli` (`Bootstrap ADMIN completado: cuenta creada.`) y `uvicorn app.main:app` hasta estado `healthy`.
  - Disponibles `GET /health` (`200`), `GET /docs` (`200`), `GET /openapi.json` (`/health`, `/auth/register`, `/auth/token`), `POST /auth/register` (`201`) y `POST /auth/token` (`200`) para `ADMIN` y `CUSTOMER`.
  - Tras `docker compose -p stockflow-id-verify ... restart db api`, `bootstrap_cli` resolvió idempotente (`Bootstrap ADMIN completado: cuenta existente preservada.`), conservándose exactamente los UUIDs (`5e6fc180-f107-4e1f-8b7d-fb6a839b98e1` para `ADMIN` y `34f84598-8ad6-4c87-b49a-02a0fe586bfc` para `CUSTOMER`), hashes Argon2id intactos y login HTTP `200` posterior para ambas cuentas; limpieza final ejecutada exclusivamente sobre `stockflow-id-verify`.
- **Regresión sin BD externa tras limpieza:** `.venv/bin/python -m pytest tests/unit/ -v` -> `236 passed, 7 warnings in 2.93s`; `.venv/bin/python -m pytest -v` (sin `TEST_DATABASE_URL`) -> `237 passed, 31 skipped, 7 warnings in 3.11s` (`31` omitidas requieren `TEST_DATABASE_URL` con marcador temporal).
- **REVISIÓN FINAL DE SEGURIDAD, CALIDAD Y PORTABILIDAD DOCKER (TDD):**
  - **RED:** Creadas [test_inbound_security_unit.py](../../tests/unit/identity/test_inbound_security_unit.py) y ampliada [test_auth_http.py](../../tests/integration/identity/test_auth_http.py) (protección de secretos en `caplog` y `ServerErrorMiddleware`, cambio real de perfil en PostgreSQL respetando `uq_users_single_admin`, factoría instrumentada para sesiones independientes y `dispose()` del `Engine`, coherencia de drivers PostgreSQL y `SecretStr` en `RegisterRequest`). Ejecución RED: `.venv/bin/python -m pytest tests/unit/identity/test_inbound_security_unit.py -v` -> `15 failed in 0.67s`; y en HTTP sobre PostgreSQL 17 marcado (`3b3f88b1-f6f2-42a9-9af9-fa0e96c3dd49`), `.venv/bin/python -m pytest tests/integration/identity/test_auth_http.py -k "test_register_commit_failure" -v` -> `1 failed, 13 deselected, 1 warning in 0.70s`.
  - **GREEN y ajustes aplicados:** Encapsulada la contraseña de `RegisterRequest` con `SecretStr` preservando su contenido exacto; mensajes públicos fijos en `_PUBLIC_IDENTITY_ERROR_MESSAGES` y `SanitizedExceptionMiddleware` (`SanitizedServerError` sin encadenamiento) junto a `disable_existing_loggers=False` en `alembic/env.py`; `build_psycopg_dsn()` y `SUPPORTED_POSTGRES_DRIVERS` (`postgres`, `postgresql`, `postgresql+psycopg`, `postgresql+psycopg2`) compartidos entre `config.py`, `database.py` y `wait_for_db.py`, imprimiendo solo el tipo de excepción ante fallos.
  - **Verificación sobre PostgreSQL 17 temporal (`TEST_DATABASE_MARKER=3b3f88b1-f6f2-42a9-9af9-fa0e96c3dd49`):** `.venv/bin/python -m pytest tests/unit/identity/test_inbound_security_unit.py -v` -> `16 passed in 0.55s`; `.venv/bin/python -m pytest tests/integration/identity/test_auth_http.py -v` -> `14 passed, 1 warning in 2.92s`; suite general completa `.venv/bin/python -m pytest -v` -> `284 passed, 7 warnings in 7.29s`.
  - **Portabilidad Docker sin bind mount y bloqueo ante fallo (`stockflow-id-nobind`):** Con override temporal `volumes: !reset []` (`[]` montajes en `api`), la imagen ejecutó `wait_for_db`, migraciones, `bootstrap_cli` y API sirviendo `/health` (`200`), `/docs` (`200`), `/auth/register` (`201`) y `/auth/token` (`200`); con `ADMIN_PASSWORD=too-short-pass`, `bootstrap_cli` falló con código `1` sin exponer la contraseña e impidió el arranque de `uvicorn`. Recursos temporales eliminados sin alterar contenedores ni volúmenes previos.
  - **Regresión final sin BD externa:** `.venv/bin/python -m pytest tests/unit/ -v` -> `252 passed, 7 warnings in 2.68s`; `.venv/bin/python -m pytest -v` (sin `TEST_DATABASE_URL`) -> `253 passed, 31 skipped, 7 warnings in 2.84s`.

---

## Matriz de trazabilidad de criterios de aceptación

| Criterio | Tareas asociadas | Cobertura principal |
| --- | --- | --- |
| **CA-ID-01** | `T-ID-01`, `T-ID-03`, `T-ID-05` | Registro válido `CUSTOMER`, política `15–128`, Argon2, `201` tras `commit()` |
| **CA-ID-02** | `T-ID-02`, `T-ID-03`, `T-ID-05` | Correo duplicado (secuencial y concurrente), savepoint/rollback, `409` |
| **CA-ID-03** | `T-ID-01`, `T-ID-03`, `T-ID-05` | Email inválido o contraseña `< 15`, `> 128` o solo espacios → `422` sin exponer contraseña |
| **CA-ID-04** | `T-ID-05` | Campo `role` o extra en `/auth/register` → `422` (`extra="forbid"`) |
| **CA-ID-05** | `T-ID-02`, `T-ID-03` | Bootstrap inicial `ADMIN` post-migración desde entorno |
| **CA-ID-06** | `T-ID-02`, `T-ID-03` | Idempotencia de bootstrap sin sobrescribir contraseña ni `UUID` |
| **CA-ID-07** | `T-ID-02`, `T-ID-03` | Fallo controlado ante `CUSTOMER` previo o `ADMIN` con otro correo |
| **CA-ID-08** | `T-ID-03` | Fallo controlado ante variables faltantes o contraseña fuera de `15–128` |
| **CA-ID-09** | `T-ID-04`, `T-ID-05` | Login OAuth2 `POST /auth/token` → `200`, JWT `HS256`, `sub`/`role`/`iat`/`exp` |
| **CA-ID-10** | `T-ID-04`, `T-ID-05` | Credenciales inválidas → `401` uniforme (`detail`) + `WWW-Authenticate: Bearer` |
| **CA-ID-11** | `T-ID-05` | Formulario `/auth/token` incompleto → `422` sin exponer credenciales |
| **CA-ID-12** | `T-ID-01`, `T-ID-04`, `T-ID-05` | JWT válido + usuario activo y rol coincidente → `AuthenticatedUser` |
| **CA-ID-13** | `T-ID-04`, `T-ID-05` | Token ausente, malformado, claims faltantes, firma errónea o expirado → `401` |
| **CA-ID-14** | `T-ID-04`, `T-ID-05` | Usuario inexistente o rol en BD distinto al token → `401` |
| **CA-ID-15** | `T-ID-04`, `T-ID-05` | `CUSTOMER` en `require_admin` → `403`; `ADMIN` en `require_customer` → `403` |
| **CA-ID-16** | `T-ID-01`, `T-ID-04`, `T-ID-05` | Suministro exclusivo de `AuthenticatedUser.user_id` verificado |
| **CA-ID-17** | `T-ID-02`, `T-ID-03`, `T-ID-05` | Hash Argon2 en `users.hashed_password` y persistencia tras reinicio Compose |
| **CA-ID-18** | `T-ID-01`, `T-ID-03`, `T-ID-04`, `T-ID-05` | Núcleo puro en unitarias, clave JWT ≥ 32 bytes y cero exposición involuntaria |
| **CA-ID-19** | `T-ID-04`, `T-ID-05` | Cuentas inactivas (`is_active=False`) rechazadas con `401` en login y JWT |
| **CA-ID-20** | `T-ID-02`, `T-ID-03`, `T-ID-05` | Unicidad de `ADMIN` bajo concurrencia e índice único parcial en PostgreSQL |
