# Registro de prompts: identity

<!-- Añadir entradas siguiendo AGENTS.md; prefijo ID. -->

## ID-001. Análisis de requisitos del módulo Identity & Access

- **Fecha:** 2026-12-14 23:49 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, análisis)
- **Etapa:** análisis

### Prompt

Comprobar el estado del repositorio local de StockFlow, actualizar referencias remotas, posicionarse en la rama `javier/identity` sin descartar cambios ni reescribir el historial, y verificar su sincronización con su referencia remota y con `develop`. Leer la documentación base del proyecto (`README.md`, `AGENTS.md`, `memory.md`, `specs/constitution.md`, `specs/requirements.md`, `docs/architecture.md`, `docs/conventions.md`, `docs/git-workflow.md`, `docs/agent-workflow.md`, `specs/identity/README.md`, `specs/templates/spec-template.md`, `requirements.txt`, `.env.example`) e inspeccionar la estructura de `app/identity/`, `app/infrastructure/` y `tests/`.

Realizar exclusivamente el análisis de requisitos del módulo Identity & Access (RF-01 a RF-04, reglas, RNF y restricciones) cubriendo: necesidades, actores/entidades/relaciones, RF, RNF y verificación, reglas de negocio, restricciones, dependencias/contratos con Inventory y Orders, y decisiones que requieran aprobación antes de redactar `spec.md`. No generar especificación, plan, tareas, código, migraciones ni commits.

### Respuesta

Se verificó el repositorio en el entorno local (`origin` en `badjavii/stockflow.git`), se actualizaron las referencias remotas con `git fetch --all --prune` y se realizó el cambio desde `develop` hacia `javier/identity` (`ab2aa47`). Se comprobó que el árbol de trabajo está limpio y que `javier/identity` está exactamente sincronizada (`0`/`0` commits de diferencia) tanto con `origin/javier/identity` como con `develop` y `origin/develop`.

Se leyeron los documentos de gobierno, arquitectura y configuración solicitados y se inspeccionó `app/identity/`, `app/infrastructure/` y `tests/`, confirmando que los paquetes del módulo y de infraestructura están vacíos (`__init__.py` de 0 bytes) y que solo existen `app/main.py` (`GET /health`) y `tests/integration/test_bootstrap.py`.

Se presentó el análisis técnico estructurado de Identity & Access:
- Necesidades, actores, entidades (`User`, `Role`, `AuthenticatedUser`) y sus relaciones por UUID.
- Requerimientos funcionales base (`RF-01` a `RF-04`) junto con propuestas derivadas (`RF-ID-01` a `RF-ID-04`).
- Requerimientos no funcionales aplicables (`RNF-01`, `RNF-02`, `RNF-05` a `RNF-10`) con estrategias de verificación y propuesta de idempotencia de bootstrap (`RNF-ID-01`).
- Reglas de negocio (`RN-07`, `RN-08`) y reglas propuestas específicas de identidad (`RN-ID-01` a `RN-ID-05`), además de restricciones (`RT-01` a `RT-07`) y elementos fuera de alcance.
- Dependencias con infraestructura común y contratos hacia `inventory` y `orders` (identidad autenticada con `user_id` UUID y `role`, validación desacoplada y FK de usuario).
- Diez decisiones abiertas para aprobación humana antes de elaborar `specs/identity/spec.md` (modelo mínimo de usuario, manejo de `role` en registro público, política de contraseña/email, formato OAuth2 en `/auth/token`, algoritmo/TTL de JWT, inclusión de `/auth/me`, mecanismo y errores del bootstrap `ADMIN`, validación stateless vs consulta en BD, formato común de errores HTTP y coordinación de infraestructura compartida).

### Observaciones

Pendiente de revisión y aprobación de Javier Otero sobre el análisis, las propuestas derivadas y las decisiones abiertas antes de avanzar a la etapa de especificación (`specs/identity/spec.md`).

## ID-002. Especificación del módulo Identity & Access

- **Fecha:** 2026-12-15 14:41 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, spec)
- **Etapa:** spec

### Prompt

Elaborar la especificación del módulo Identity & Access en `specs/identity/spec.md` sobre la rama `javier/identity`, verificando su estado y sincronización remota sin perder cambios locales y usando `specs/templates/spec-template.md`, `AGENTS.md`, `memory.md`, la constitución, los requisitos, la arquitectura, las convenciones y el registro `ID-001`.

Cubrir los requisitos `RF-01` a `RF-04` y los mecanismos de identidad y autorización consumidos por Inventory y Orders, evaluando e incorporando las orientaciones propuestas (correo único, registro público exclusivo para `CUSTOMER`, Argon2, OAuth2 en `/auth/token`, JWT `HS256` con expiración configurable de 60 minutos, validación de existencia y autorización vigente del usuario por UUID y perfil, creación idempotente de `ADMIN` inicial desde entorno sin duplicar ni restablecer contraseñas ni elevar a un `CUSTOMER` existente, respuestas HTTP `401`/`403`/`409`, y exclusión de recuperación de contraseñas, refresh tokens, administración completa de usuarios o `/auth/me`). Diferenciar requisitos base de comportamientos derivados y orientaciones, incluir criterios de aceptación verificables `CA-ID-XX` positivos y negativos, señalar decisiones pendientes de aprobación y no generar `plan.md`, `tasks.md`, código, pruebas, cambios de infraestructura ni commits.

### Respuesta

Se verificó el repositorio en `javier/identity` (`e8d05e9`), con árbol limpio, sincronización exacta con `origin/javier/identity` (`0`/`0`) y 2 commits por delante de `origin/develop` tras la actualización previa con `git fetch --all --prune`.

Se creó `specs/identity/spec.md` en estado `propuesta` siguiendo `specs/templates/spec-template.md`, estructurado en los siete apartados requeridos y describiendo exclusivamente el comportamiento exigible al módulo sin detalles internos de implementación:
- **Alcance, actores y entidades:** definición de `User` (UUID, correo único, hash Argon2, perfil), `Role` (`ADMIN` y `CUSTOMER`), identidad autenticada y token JWT, además de las relaciones por `UUID` hacia Orders y la independencia respecto a Inventory y Orders.
- **Requisitos y reglas:** conservación de `RF-01` a `RF-04`, `RNF-01`, `RNF-02`, `RNF-05` a `RNF-10`, `RN-07`, `RN-08` y `RT-01` a `RT-07`, diferenciados explícitamente de los comportamientos derivados (`RF-ID-01` a `RF-ID-05`, `RNF-ID-01`) y reglas propuestas (`RN-ID-01` a `RN-ID-06`), más el alcance excluido.
- **Criterios de aceptación:** 18 criterios (`CA-ID-01` a `CA-ID-18`) que cubren escenarios positivos y negativos de registro público, prevención de escalado de privilegios, inicialización idempotente del `ADMIN`, autenticación OAuth2/JWT, validación de existencia y autorización vigente, control por perfil/propiedad, persistencia Argon2 tras reinicio y aislamiento hexagonal.
- **Decisiones abiertas:** identificadas 6 decisiones pendientes antes de `plan.md` sobre política de contraseñas y normalización de correo, atributos de `User`, manejo exacto de campos extra/`role` en `/auth/register`, formato común de errores HTTP (`RNF-10`), contratos consumidos por Inventory y Orders (incluyendo `RF-06` y nombre de FK `users.id`) y mecanismo de ejecución del bootstrap `ADMIN`.

### Observaciones

Pendiente de revisión y aprobación de Javier Otero sobre `specs/identity/spec.md` y las decisiones abiertas antes de avanzar a `specs/identity/plan.md`.

## ID-003. Planificación del módulo Identity & Access

- **Fecha:** 2026-12-15 15:04 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, plan)
- **Etapa:** plan

### Prompt

Elaborar `specs/identity/plan.md` sobre la rama `javier/identity` siguiendo `specs/templates/plan-template.md` y a partir de `specs/identity/spec.md`, los documentos de gobierno del proyecto y los registros `ID-001` e `ID-002`.

Incorporar las decisiones técnicas indicadas (entidad `User` con `id`, `email`, `password_hash`, `role` y `created_at` sin `is_active`; `Role` con `ADMIN` y `CUSTOMER`; normalización `strip().lower()` de correo; contraseñas de 15 a 128 caracteres sin modificar contenido ni solo espacios; Argon2 con `pwdlib`; rechazo de campos extra en registro con `422`; OAuth2 en `POST /auth/token` con `username`; JWT `HS256` con TTL configurable de 60 minutos; validación de existencia y coincidencia de rol en BD; `AuthenticatedUser(user_id, role)`; formato `detail` con `WWW-Authenticate: Bearer` en `401`; tabla `users`; inicialización idempotente de `ADMIN` mediante procedimiento explícito post-migración y pre-arranque en Docker Compose; mantener `requirements.txt`). Identificar contradicciones y ajustes necesarios en `spec.md`, diseñar la arquitectura hexagonal (puertos `UserRepository`, `PasswordHasher`, `TokenService`), definir los contratos para Inventory y Orders y las decisiones transversales por coordinar, y diseñar la estrategia TDD para `CA-ID-01` a `CA-ID-18`. No crear `tasks.md`, no implementar código ni pruebas, no modificar archivos comunes, no añadir dependencias y no realizar commits ni pushes.

### Respuesta

Se verificó la rama `javier/identity` (`74e50fb`, limpia y sincronizada con `origin/javier/identity`) y se creó `specs/identity/plan.md` en estado `propuesta` con las seis secciones de `specs/templates/plan-template.md`:
- **Organización y diseño hexagonal:** estructura de archivos en `app/identity/` (`domain/`, `application/ports/`, `adapters/inbound/`, `adapters/outbound/`), manteniendo `__init__.py` vacíos y el cumplimiento obligatorio de la convención Doxygen en la implementación futura; puertos mínimos con `Protocol` (`UserRepository`, `PasswordHasher`, `TokenService`), casos de uso y mapeo HTTP (`detail` y `WWW-Authenticate: Bearer`).
- **Persistencia y bootstrap:** diseño físico de la tabla `users` (`id` UUID PK, `email` único, `password_hash`, `role` con restricción `CHECK`, `created_at` UTC), coordinación de sesiones y Alembic en infraestructura común, y ejecución explícita de `bootstrap_cli` tras migraciones manejando configuración incompleta, concurrencia y cambios en `ADMIN_EMAIL`.
- **Contratos y coordinación transversal:** exposición de `AuthenticatedUser(user_id, role)` y dependencias `get_current_user` / `require_admin` sin acoplar a Inventory ni Orders con ORM/JWT; listado explícito de decisiones transversales pendientes de acuerdo con Gustavo y Marco (`users.id`, formato global de errores, permisos `RF-06`, infraestructura común y migraciones).
- **Estrategia TDD:** cobertura planificada para `CA-ID-01` a `CA-ID-18` diferenciando unitarias de dominio, casos de uso con dobles en memoria, adaptadores criptográficos, integración PostgreSQL, pruebas HTTP y pruebas de bootstrap/reinicio.
- **Ajustes detectados sobre `spec.md`:** cambio de rango de contraseña (de 8–128 propuestos a 15–128 sin alterar texto ni solo espacios), cierre de atributos de `User` sin `is_active` (redefiniendo `CA-ID-14` como existencia y coincidencia de rol), rechazo estricto `422` de `role`/campos extra en `CA-ID-04`, formato `detail` + `WWW-Authenticate: Bearer`, y bootstrap explícito pre-arranque con manejo de concurrencia y cambio de `ADMIN_EMAIL`.

### Observaciones

Pendiente de revisión y aprobación de Javier Otero sobre `specs/identity/plan.md`, los ajustes propuestos para `specs/identity/spec.md` y la coordinación de decisiones transversales con Inventory y Orders antes de pasar a `tasks.md`.

## ID-004. Consolidación y aprobación de especificación y plan de Identity & Access

- **Fecha:** 2026-12-16 12:25 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, revisión)
- **Etapa:** revisión

### Prompt

Comprobar el estado de `javier/identity`, conservar los cambios locales existentes y actualizarla mediante merge con `origin/develop` tras la integración de Orders (PR #5) y la restauración documental (PR #6). Analizar la implementación de Orders (`app/orders/`, `specs/orders/`), el modelo `app/identity/adapters/outbound/persistence/models.py`, `alembic/` (`alembic.ini`, `env.py`, `versions/`), `docker-compose.yml` y `requirements.txt`.

Consolidar `specs/identity/spec.md`, `specs/identity/plan.md` y `specs/identity/README.md` incorporando las decisiones aprobadas por el responsable de Identity y coordinador técnico: entidad `User` adaptada a la tabla `users` existente (conservando `full_name`, `is_active` con rechazo de cuentas inactivas, y `updated_at`, mapeando `password_hash` a `hashed_password`), contraseñas de 15 a 128 caracteres, correo `strip().lower()`, registro público solo `CUSTOMER` con rechazo `422` de campos extra, OAuth2 `/auth/token`, JWT `HS256` (clave ≥ 32 bytes, claims `sub`, `role`, `iat`, `exp`, 60 min), bootstrap `ADMIN` explícito post-migraciones, nueva migración sobre `508bfd71d702` con índice único parcial de `ADMIN` y restricción de roles, infraestructura SQLAlchemy compartida con savepoints/rollback ante `IntegrityError`, contratos `AuthenticatedUser`, `get_current_user`, `require_admin`, `require_customer` y separación de permisos de Orders. Identificar los componentes simulados de Orders y su plan de sustitución en integración, ampliar la estrategia TDD y pasar `spec.md` y `plan.md` a estado aprobado sin implementar código, migraciones, pruebas, `tasks.md` ni commits.

### Respuesta

Se actualizó `javier/identity` mediante merge limpio con `origin/develop` (`6e82de4`) conservando los cambios locales previos. Se inspeccionaron `app/identity/adapters/outbound/persistence/models.py`, `app/orders/`, `specs/orders/`, `alembic/`, `docker-compose.yml` y `requirements.txt`, verificando el esquema existente de `users` (`000000000000`), la FK `orders.customer_id` (`508bfd71d702`), el placeholder `get_current_user_id` y los mocks de repositorio/inventario en `app/orders/adapters/inbound/http/router.py`.

Se actualizaron `specs/identity/spec.md` (estado `aprobada`, criterios `CA-ID-01` a `CA-ID-20`, sección de decisiones adoptadas), `specs/identity/plan.md` (estado `aprobada`, mapeo `password_hash` ↔ `hashed_password`, nueva migración sobre el head `508bfd71d702`, recuperación transaccional por savepoint/rollback ante `IntegrityError`, estrategia TDD ampliada a concurrencia, usuarios inactivos, unicidad de `ADMIN`, claims JWT y protección de secretos, más plan de sustitución de simulaciones en Orders) y `specs/identity/README.md`. No se modificó Orders, Inventory, infraestructura común ni código funcional, y no se realizaron commits ni pushes.

### Observaciones

Decisiones internas, de persistencia, arquitectura compartida, concurrencia y contratos entre módulos aprobadas por Javier Otero como responsable de Identity y coordinador técnico. Quedan pendientes de ejecución la definición de `tasks.md`, la implementación TDD (incluida la nueva migración sobre `508bfd71d702`), la consolidación de infraestructura común y la integración posterior con Orders e Inventory.

## ID-005. Definición de tareas del módulo Identity & Access

- **Fecha:** 2026-12-16 12:41 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, tasks)
- **Etapa:** tasks

### Prompt

Elaborar `specs/identity/tasks.md` sobre la rama `javier/identity` siguiendo `specs/templates/tasks-template.md` y a partir de `AGENTS.md`, `memory.md`, la constitución, los requisitos, `specs/identity/spec.md`, `specs/identity/plan.md`, `specs/identity/README.md`, `docs/conventions.md`, `docs/git-workflow.md` y `docs/prompts/identity.md`.

Organizar el desarrollo en cinco tareas principales (`T-ID-01` Dominio y contratos, `T-ID-02` Infraestructura y persistencia, `T-ID-03` Registro e inicialización, `T-ID-04` Autenticación y autorización, `T-ID-05` Integración y verificación) garantizando trazabilidad completa de `CA-ID-01` a `CA-ID-20`, dependencias, comportamientos a probar, verificación, secuencia de ejecución y ciclos TDD (`RED`, `GREEN`, `REFACTOR`, `REGRESIÓN`). Incorporar en `tasks.md` y ajustar únicamente en `spec.md` y `plan.md` las precisiones técnicas sobre claves JWT (fuente aleatoria criptográficamente segura; comprobación de 32 bytes sin presentarla como medición de entropía), retorno legítimo de tokens en autenticación vs exposición involuntaria en errores/logs/otras respuestas, comprobación previa del head de Alembic sin reescribir migraciones, confirmación transaccional antes de responder éxito en escritura, uso de contratos existentes sin modificar Orders ni sus simulaciones y separación entre pruebas unitarias sin PostgreSQL e integración en BD aislada. Actualizar `specs/identity/README.md` y no implementar código, pruebas, migraciones, cambios en Orders/Inventory, nuevas dependencias, commits ni marcar tareas completadas.

### Respuesta

Se crearon las tareas en `specs/identity/tasks.md` estructuradas en `T-ID-01` a `T-ID-05` en orden secuencial, cada una con objetivo, alcance/componentes, requisitos/reglas/criterios asociados, dependencias, comportamientos a probar, resultado esperado, criterios de verificación, evidencia TDD pendiente y estado sin completar, además de una matriz de trazabilidad que cubre `CA-ID-01` a `CA-ID-20`.

Se aplicaron las precisiones técnicas solicitadas en `specs/identity/spec.md` y `specs/identity/plan.md` (aclaración de longitud mínima de 32 bytes de clave JWT frente a fuente aleatoria criptográficamente segura, retorno legítimo de token en `POST /auth/token` vs protección ante exposición involuntaria, comprobación previa del head de Alembic `508bfd71d702`, confirmación transaccional antes de responder éxito en escrituras y respeto a los casos de uso y mocks actuales de Orders) y se actualizó `specs/identity/README.md`. No se creó código Python, pruebas, migraciones ni commits.

### Observaciones

Pendiente de revisión de `specs/identity/tasks.md` por Javier Otero antes de comenzar inmediatamente la implementación TDD de `T-ID-01`.

## ID-006. Implementación TDD de T-ID-01 (Dominio y contratos)

- **Fecha:** 2026-12-16 12:55 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, RED / GREEN / refactor)
- **Etapa:** GREEN

### Prompt

Ejecutar exclusivamente la tarea `T-ID-01` (Dominio y contratos) sobre `javier/identity` siguiendo `AGENTS.md`, `memory.md`, la constitución, `docs/conventions.md`, `specs/identity/spec.md`, `specs/identity/plan.md` y `specs/identity/tasks.md`.

Desarrollar mediante TDD (`RED`, `GREEN`, `REFACTOR`, `REGRESIÓN`) `app/identity/domain/models.py`, `app/identity/domain/exceptions.py`, `app/identity/application/ports/user_repository.py`, `password_hasher.py`, `token_service.py`, `tests/unit/identity/__init__.py`, `tests/unit/identity/fakes.py` y `tests/unit/identity/test_domain.py`, aplicando `typing.Protocol`, la convención Doxygen con autoría de Javier Otero, separación entre `password_hash` en `User` y validador independiente de contraseñas en texto plano, ocultación de `password_hash` en representaciones, ausencia de dependencias externas en el núcleo, datos sintéticos y sin modificar ORM existente, migraciones, Orders, Inventory, infraestructura común ni realizar commits.

### Respuesta

Ante la ausencia de `pytest` en el Python del sistema (`3.14.8`), Javier autorizó crear `.venv` local con Python `3.12.16` vía `uv` e instalar `requirements.txt` (sin modificar dependencias ni el repositorio).

Se ejecutó el ciclo TDD completo para `T-ID-01`:
- **RED:** con esqueletos de contratos y `tests/unit/identity/test_domain.py` (23 casos sintéticos), `.venv/bin/python -m pytest tests/unit/identity/ -v` produjo `21 failed, 2 passed in 0.17s` por ausencia de normalización/validación de correo, ocultación de `password_hash`, validación de `Role`, política de contraseñas `15–128`, inmutabilidad de `AuthenticatedUser`/`TokenPayload` y lógica de los dobles.
- **GREEN:** se implementaron `Role`, `User` (`password_hash` con `repr=False`), `AuthenticatedUser`, `validate_email`, `validate_password` (`15–128` caracteres sin alterar contenido ni solo espacios), la jerarquía `IdentityError`, los tres protocolos (`UserRepository`, `PasswordHasher`, `TokenService` con `TokenPayload`) y `FakeUserRepository`, `FakePasswordHasher` y `FakeTokenService`, obteniendo `23 passed in 0.05s`.
- **REFACTOR y REGRESIÓN:** se extrajo `normalize_email()` para reutilizarla en `validate_email()` y `FakeUserRepository.get_by_email()`, y se añadió validación de `UUID`/`Role` en `TokenPayload.__post_init__()`. La regresión con `.venv/bin/python -m pytest tests/unit/identity/ -v` dio `23 passed in 0.05s` y `.venv/bin/python -m pytest -v` dio `106 passed, 7 warnings in 2.77s` (`1` bootstrap + `23` Identity + `82` Orders; `0` fallos). Todos los archivos no vacíos cumplen la convención Doxygen y `tests/unit/identity/__init__.py` permanece vacío.

Se actualizaron `T-ID-01` en `specs/identity/tasks.md` y `specs/identity/README.md` sin tocar `T-ID-02` ni realizar commits.

### Observaciones

Pendiente de auditoría y commit de `T-ID-01` por Javier Otero antes de comenzar `T-ID-02`.

## ID-007. Ajustes de revisión TDD sobre T-ID-01

- **Fecha:** 2026-12-16 13:12 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, RED / GREEN / refactor)
- **Etapa:** refactor

### Prompt

Aplicar mediante TDD los ajustes puntuales previos al commit de `T-ID-01`: corregir la terminología Doxygen de `PasswordHasher` a hashing, validar que `created_at` y `updated_at` (si está presente) sean fechas conscientes de zona horaria coherentes con UTC rechazando fechas sin zona horaria, documentar `EmailAlreadyExistsError`, `AdminBootstrapConflictError` e `IdentityPersistenceError` en `UserRepository.add`, impedir sobrescritura por UUID duplicado y limitar a un máximo de un `ADMIN` en `FakeUserRepository`, y reforzar la validación sintáctica básica del correo con casos negativos sin dependencias externas ni cambios en la política de normalización. Ejecutar primero RED y luego GREEN y regresión con `.venv/bin/python`, actualizar `specs/identity/tasks.md`, mantener la convención Doxygen y no tocar `T-ID-02`, Orders, Inventory, infraestructura común ni hacer commits.

### Respuesta

Se ejecutó el ciclo TDD para los ajustes solicitados:
- **RED:** se añadieron en `tests/unit/identity/test_domain.py` 9 casos negativos de sintaxis de correo (puntos consecutivos o en extremos, guiones inválidos en dominio, TLD insuficiente y `@` múltiple), validación de fechas UTC frente a naive y offsets distintos de UTC en `created_at`/`updated_at`, y pruebas en `FakeUserRepository` para UUID duplicado y segundo `ADMIN`. `.venv/bin/python -m pytest tests/unit/identity/ -v` registró `11 failed, 23 passed in 0.18s`.
- **GREEN y regresión:** se corrigió la terminología en `app/identity/application/ports/password_hasher.py`, se documentaron las tres excepciones en `UserRepository.add`, se añadieron `_validate_utc_datetime()` y `_has_valid_email_syntax()` en `app/identity/domain/models.py` (sin dependencias externas y preservando la normalización `strip().lower()` y límite de 255 caracteres) y se actualizaron las validaciones en `tests/unit/identity/fakes.py`. La ejecución de `.venv/bin/python -m pytest tests/unit/identity/ -v` obtuvo `34 passed in 0.05s` y `.venv/bin/python -m pytest -v` obtuvo `117 passed, 7 warnings in 1.08s` (`1` bootstrap + `34` Identity + `82` Orders; `0` fallos).

Se actualizaron la evidencia de `T-ID-01` en `specs/identity/tasks.md` y el conteo en `specs/identity/README.md` sin iniciar `T-ID-02` ni realizar commits.

### Observaciones

Ajustes de `T-ID-01` verificados; pendiente de revisión final y commit por Javier Otero antes de comenzar `T-ID-02`.

## ID-008. Implementación TDD de T-ID-02 (Infraestructura y persistencia)

- **Fecha:** 2026-12-16 13:21 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, RED / GREEN / refactor)
- **Etapa:** GREEN

### Prompt

Implementar exclusivamente la tarea `T-ID-02` (Infraestructura y persistencia) sobre `javier/identity` reutilizando `.venv` (Python 3.12) y los contratos de `T-ID-01`. Desarrollar `app/infrastructure/config.py`, `app/infrastructure/database.py`, la adaptación de `app/identity/adapters/outbound/persistence/models.py` a la `Base` común conservando compatibilidad temporal con Orders, `app/identity/adapters/outbound/persistence/mapper.py`, `app/identity/adapters/outbound/persistence/user_repository.py` (con savepoints `session.begin_nested()` y diferenciación de errores PostgreSQL sin commits independientes), la configuración de `alembic.ini` y `alembic/env.py` vía `DATABASE_URL`, y una nueva migración desde el head vigente con `ck_users_role` y `uq_users_single_admin` sin reescribir migraciones previas. Ejecutar ciclos TDD (`RED`, `GREEN`, `REFACTOR`, `REGRESIÓN`) con pruebas unitarias e integración en PostgreSQL 17 real aislado (autorizado Docker temporal sin tocar contenedores/volúmenes existentes), aplicar convención Doxygen, actualizar `tasks.md` y `README.md`, y no modificar Orders/Inventory ni realizar commits.

### Respuesta

Se inspeccionaron `app/identity/adapters/outbound/persistence/models.py`, `app/orders/adapters/outbound/persistence/models.py`, `alembic.ini`, `alembic/env.py` y las migraciones existentes (`508bfd71d702` como head vigente). Se implementó `T-ID-02` mediante TDD:
- **Configuración e infraestructura (`config.py`, `database.py`):** `Settings` con `pydantic-settings` (`DATABASE_URL` y `JWT_SECRET_KEY` en `SecretStr`, `hide_input_in_errors=True`, clave ≥ 32 bytes, `HS256`, TTL 60 min por defecto, sin validación ni conexión automática al importar), `Base` declarativa común, `normalize_sqlalchemy_database_url()`, `create_db_engine()`, `create_session_factory()` y `session_scope()`. RED inicial `8 failed, 1 passed`; GREEN `9 passed` junto con `UserModel` y `UserMapper` (`password_hash` ↔ `hashed_password`, `full_name`, `is_active`, conversión UTC de `created_at`/`updated_at`).
- **Repositorio PostgreSQL (`user_repository.py`):** `SqlAlchemyUserRepository` con `begin_nested()` (savepoint) en `add()`, sin `commit()` independientes, clasificando `users_email_key` (`EmailAlreadyExistsError`), `uq_users_single_admin` (`AdminBootstrapConflictError`) y otros fallos (`IdentityPersistenceError`). RED `2 failed, 1 passed`; unitarias Identity completas `46 passed in 0.46s`.
- **Alembic y PostgreSQL 17:** se eliminó la URL con contraseña de `alembic.ini`, se configuró `alembic/env.py` con `DATABASE_URL` y metadatos combinados de `SharedBase` y `OrdersBase`, y se creó la revisión `b21ee5d4c351_add_users_constraints.py` sobre `508bfd71d702` con `ck_users_role` y `uq_users_single_admin`. Sobre un contenedor temporal aislado `postgres:17` (`stockflow-pg17-test`, posteriormente detenido y eliminado) pasaron `alembic upgrade head`, `alembic check` (`No new upgrade operations detected.`), `alembic downgrade 508bfd71d702` y `alembic upgrade head`, más `9 passed in 0.42s` en `tests/integration/identity/` (persistencia, restricciones, savepoints, rollback, concurrencia de correo y concurrencia de `ADMIN`).
- **Regresión:** con PostgreSQL 17 aislado `138 passed, 7 warnings in 1.21s`; unitarias sin BD `128 passed in 0.81s`; suite sin `TEST_DATABASE_URL` `129 passed, 9 skipped in 0.93s`.

Se actualizaron `T-ID-02` en `specs/identity/tasks.md` y `specs/identity/README.md` sin iniciar `T-ID-03`, sin modificar Orders ni Inventory y sin realizar commits.

### Observaciones

Implementación y verificación en PostgreSQL 17 de `T-ID-02` completadas; pendiente de auditoría y commit por Javier Otero antes de comenzar `T-ID-03`.

## ID-009. Ajustes de auditoría TDD sobre T-ID-02

- **Fecha:** 2026-12-16 18:02 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, RED / GREEN / refactor)
- **Etapa:** refactor

### Prompt

Aplicar mediante TDD los ajustes de auditoría previos al commit de `T-ID-02`: eliminar cualquier fallback hacia `DATABASE_URL` en `tests/integration/identity/conftest.py`, exigir una base de pruebas temporal explícitamente configurada y verificada con múltiples garantías (rechazando desarrollo y omitiendo si no está autorizada sin modificar `os.environ["DATABASE_URL"]`), asegurar que Alembic y el Engine compartan exactamente la conexión aislada, mantener una única `sqlalchemy.url` vacía en `alembic.ini` permitiendo migraciones sin `JWT_SECRET_KEY` ni credenciales administrativas, activar `hide_parameters=True` en el Engine SQLAlchemy, clasificar `IntegrityError` estrictamente por `SQLSTATE` y `constraint_name` sin texto ambiguo ni encadenamiento que exponga parámetros o secretos y sin ocultar errores inesperados, sustituir `importlib.reload()` por importación en subproceso limpio, reforzar validación estructural de `DATABASE_URL` sin conexiones y mantener unitarias independientes de `.env` y variables reales. Repetir pruebas sobre PostgreSQL 17 aislado y verificar `alembic check`, `upgrade` y `downgrade`, actualizando `tasks.md` y `README.md` sin tocar Orders, Inventory ni hacer commits.

### Respuesta

Se ejecutó el ciclo TDD sobre los ajustes de auditoría:
- **RED:** se incorporaron pruebas en `tests/unit/identity/test_config.py`, `test_user_repository_unit.py` y `test_test_db_isolation.py`, obteniendo `18 failed, 49 passed in 1.18s`.
- **Correcciones aplicadas:** se creó `tests/integration/identity/isolation.py` (`resolve_authorized_test_database_url`) exigiendo `TEST_DATABASE_URL` y `TEST_DATABASE_ISOLATED=1` y rechazando host `db`, nombres reservados (`stockflow`, `postgres`, `template0`, `template1`) o coincidencia con `DATABASE_URL` (entorno o `.env`); se actualizó `conftest.py` sin mutar `os.environ["DATABASE_URL"]` y verificando `SELECT current_database()` antes de migrar/truncar; se separó `DatabaseSettings` de `Settings` en `app/infrastructure/config.py` con validación estructural vía `make_url` sin conexión; se añadió `hide_parameters=True` y `resolve_alembic_database_url()` (priorizando `sqlalchemy.url` explícito) en `app/infrastructure/database.py` y `alembic/env.py`; y en `SqlAlchemyUserRepository` se restringió `_classify_integrity_error` a `SQLSTATE` + `constraint_name` elevando con `from None`.
- **Verificación y regresión:** `.venv/bin/python -m pytest tests/unit/identity/ -v` → `67 passed in 1.45s` (con importación en subproceso limpio sin `importlib.reload()`); en PostgreSQL 17 aislado (`stockflow-pg17-test`) sin `JWT_SECRET_KEY` ni `ADMIN_*`, `alembic upgrade head`, `alembic check` (`No new upgrade operations detected.`), `alembic downgrade 508bfd71d702` y `alembic upgrade head` pasaron limpiamente; con `TEST_DATABASE_URL`, `TEST_DATABASE_ISOLATED=1` y `DATABASE_URL` simultánea apuntando a otro destino, `.venv/bin/python -m pytest -v` dio `160 passed, 7 warnings in 1.85s` (`10` integración + `1` bootstrap + `67` unitarias Identity + `82` Orders); `.venv/bin/python -m pytest tests/unit/ -v` dio `149 passed, 7 warnings in 1.65s`; y con `DATABASE_URL` sin `TEST_DATABASE_URL` dio `150 passed, 10 skipped, 7 warnings in 1.60s`. El contenedor temporal fue detenido y eliminado.

Se actualizaron la evidencia de `T-ID-02` en `specs/identity/tasks.md` y `specs/identity/README.md` manteniendo intacta la revisión `b21ee5d4c351` y sin iniciar `T-ID-03` ni realizar commits.

### Observaciones

Ajustes de auditoría de `T-ID-02` verificados; pendiente de revisión final y commit por Javier Otero antes de comenzar `T-ID-03`.

---

## ID-010. Implementación TDD de T-ID-03 (Registro e inicialización)

- **Fecha:** 2026-12-16 18:12 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, RED / GREEN / refactor)
- **Etapa:** GREEN

### Prompt

Implementar mediante TDD exclusivamente la tarea `T-ID-03` (registro e inicialización) del módulo Identity & Access en `javier/identity`, aplicando la convención Doxygen con autoría de Javier Otero y reutilizando la infraestructura de `T-ID-01` y `T-ID-02`. Desarrollar `Argon2PasswordHasher` (`pwdlib[argon2]` con `PasswordHash.recommended()`), `RegisterCustomer` (rol fijo `CUSTOMER`, sin contraseña en claro ni commits), `BootstrapAdmin` (idempotencia, conservación de UUID/hash ante cambios de contraseña, rechazo controlado de colisiones con `CUSTOMER`, segundo `ADMIN` o cuenta inactiva, y recuperación ante inserciones concurrentes con igual y distinto correo) y `bootstrap_cli.py` (confirmación/reversión transaccional, código de salida y liberación de recursos sin exponer secretos). Reforzar la verificación de propiedad de la instancia PostgreSQL 17 temporal y desechable antes de operaciones destructivas, sin usar `TEST_DATABASE_ISOLATED=1` ni el nombre de la base como garantías suficientes por sí solas. Actualizar `specs/identity/tasks.md`, `specs/identity/README.md` y registrar la interacción como `ID-010` en `docs/prompts/identity.md`, sin iniciar `T-ID-04`, modificar otros módulos ni realizar commits o pushes.

### Respuesta

Se reforzó la guardia de aislamiento en [isolation.py](../../tests/integration/identity/isolation.py), [conftest.py](../../tests/integration/identity/conftest.py) y [test_test_db_isolation.py](../../tests/unit/identity/test_test_db_isolation.py) para exigir un marcador único de ejecución (`TEST_DATABASE_MARKER`) verificado en el comentario de `pg_database` antes de ejecutar migraciones o `TRUNCATE`. En ciclo TDD se implementaron [argon2_hasher.py](../../app/identity/adapters/outbound/argon2_hasher.py), [register_customer.py](../../app/identity/application/register_customer.py), [bootstrap_admin.py](../../app/identity/application/bootstrap_admin.py) y [bootstrap_cli.py](../../app/identity/adapters/inbound/bootstrap_cli.py), junto con sus pruebas en `tests/unit/identity/` y [test_bootstrap_admin_integration.py](../../tests/integration/identity/test_bootstrap_admin_integration.py). En RED se obtuvieron `29 failed, 12 passed in 0.73s`; en GREEN, `.venv/bin/python -m pytest tests/unit/identity/ -v` arrojó `98 passed in 1.34s` y la suite de integración sobre un contenedor PostgreSQL 17 temporal verificado mediante marcador dio `16 passed in 1.90s`. Tras refactorizar el encadenamiento de errores y extender la verificación de independencia a `app/identity/application`, `.venv/bin/python -m pytest tests/unit/ -v` pasó con `180 passed, 7 warnings in 2.08s`, `.venv/bin/python -m pytest -v` sin base de pruebas dio `181 passed, 16 skipped, 7 warnings in 2.10s`, y con PostgreSQL 17 temporal aislado dio `197 passed, 7 warnings in 3.67s`. Se actualizaron `specs/identity/tasks.md` y `specs/identity/README.md` marcando `T-ID-03` como completada.

### Observaciones

Implementación y verificación de `T-ID-03` completadas; pendiente de revisión, auditoría y commit por Javier Otero antes de comenzar `T-ID-04`.

---

## ID-011. Corrección TDD de condición de carrera en BootstrapAdmin y concurrencia de RegisterCustomer (T-ID-03)

- **Fecha:** 2026-12-16 18:31 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, RED / GREEN / revisión)
- **Etapa:** revisión

### Prompt

Realizar antes del commit de `T-ID-03` una corrección puntual mediante TDD en `BootstrapAdmin` para resolver la condición de carrera entre `get_by_email()` y `exists_by_role(Role.ADMIN)`: si otro proceso crea el mismo administrador entre ambas consultas, debe resolverse idempotentemente en lugar de generar `AdminBootstrapConflictError`. Escribir una prueba determinista con doble de repositorio que reproduzca exactamente esa secuencia, corregir el comportamiento reconsultando el correo antes de rechazar, conservar la recuperación mediante savepoints y la distinción entre `ADMIN` existente, `CUSTOMER` y errores inesperados, y verificar que un `ADMIN` inactivo siga rechazándose sin modificaciones. Añadir además una prueba de registros concurrentes con `RegisterCustomer` en PostgreSQL aislado verificando que solo se persista un cliente, manteniendo el aislamiento mediante `TEST_DATABASE_MARKER`. Reejecutar unitarias, integración y regresión general, actualizar `specs/identity/tasks.md` y `specs/identity/README.md`, y registrar la revisión como `ID-011` en `docs/prompts/identity.md`, sin modificar `Orders` ni `Inventory`, sin iniciar `T-ID-04` y sin realizar commits o pushes.

### Respuesta

Se añadieron en [test_bootstrap_admin.py](../../tests/unit/identity/test_bootstrap_admin.py) dos pruebas unitarias deterministas mediante doble de repositorio para reproducir la creación concurrente de un `ADMIN` activo e inactivo entre `get_by_email()` y `exists_by_role(Role.ADMIN)` (`2 failed, 15 passed in 0.41s` en fase RED), y en [test_bootstrap_admin_integration.py](../../tests/integration/identity/test_bootstrap_admin_integration.py) la prueba de registros concurrentes de `RegisterCustomer` sobre PostgreSQL 17 aislado. Se corrigió [bootstrap_admin.py](../../app/identity/application/bootstrap_admin.py) para reconsultar `get_by_email` cuando `exists_by_role(Role.ADMIN)` retorna verdadero antes de lanzar `AdminBootstrapConflictError`, preservando savepoints, rechazo sin alteración de `ADMIN` inactivo, colisión con `CUSTOMER` y propagación de errores inesperados. En GREEN y regresión: `.venv/bin/python -m pytest tests/unit/identity/test_bootstrap_admin.py -v` -> `17 passed in 0.44s`; `.venv/bin/python -m pytest tests/unit/identity/ -v` -> `100 passed in 1.52s`; `.venv/bin/python -m pytest tests/unit/ -v` -> `182 passed, 7 warnings in 2.46s`; sobre PostgreSQL 17 temporal aislado con `TEST_DATABASE_MARKER`, `.venv/bin/python -m pytest tests/integration/identity/ -v` -> `17 passed in 2.25s` y `.venv/bin/python -m pytest -v` -> `200 passed, 7 warnings in 4.12s`; sin `TEST_DATABASE_URL`, `.venv/bin/python -m pytest -v` -> `183 passed, 17 skipped, 7 warnings in 2.53s`. Se actualizaron `specs/identity/tasks.md` y `specs/identity/README.md`.

### Observaciones

Corrección puntual de `T-ID-03` verificada y lista para revisión final y commit por Javier Otero antes de comenzar `T-ID-04`.

---

## ID-012. Implementación TDD de T-ID-04 (Autenticación y autorización)

- **Fecha:** 2026-12-16 18:37 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, RED / GREEN / refactor)
- **Etapa:** GREEN

### Prompt

Implementar mediante TDD exclusivamente la tarea `T-ID-04` (autenticación y autorización) de Identity & Access en `javier/identity`, siguiendo `AGENTS.md`, `memory.md`, la convención Doxygen con autoría de Javier Otero y los documentos SDD aprobados. Desarrollar `PyJWTTokenService` (`HS256`, clave mínima de 32 bytes, TTL predeterminado de 60 minutos, claims `sub`, `role`, `iat` y `exp` en `NumericDate` UTC, validación estricta sin desactivar comprobaciones de PyJWT ni exponer tokens o claves en `InvalidTokenError`), `AuthenticateUser` (validación/normalización de correo, preservación exacta de contraseña, verificación sintética de hash en cuentas inexistentes sin generar un nuevo hash costoso por intento fallido ni afirmar tiempo constante absoluto, rechazo uniforme con `InvalidCredentialsError` y propagación de errores inesperados), `ResolveAuthenticatedUser` (`UserNotFoundError`, `InactiveUserError`, `RoleMismatchError`, retornando únicamente `AuthenticatedUser(user_id, role)`) y `authorization.py` (separando `ADMIN` y `CUSTOMER` con `InsufficientPermissionsError` sin herencia implícita de permisos de cliente para `ADMIN`). Actualizar `specs/identity/tasks.md`, `specs/identity/README.md` y registrar la interacción como `ID-012` en `docs/prompts/identity.md`, sin iniciar `T-ID-05`, modificar otros módulos ni realizar commits o pushes.

### Respuesta

Se ejecutó el ciclo TDD creando los esqueletos y pruebas en [test_jwt_token_service.py](../../tests/unit/identity/test_jwt_token_service.py), [test_authenticate_user.py](../../tests/unit/identity/test_authenticate_user.py), [test_resolve_identity.py](../../tests/unit/identity/test_resolve_identity.py) y [test_authorization.py](../../tests/unit/identity/test_authorization.py) (`38 failed in 0.34s` en RED). Se implementaron [jwt_token_service.py](../../app/identity/adapters/outbound/jwt_token_service.py), [authenticate_user.py](../../app/identity/application/authenticate_user.py), [resolve_identity.py](../../app/identity/application/resolve_identity.py) y [authorization.py](../../app/identity/application/authorization.py) (`38 passed, 1 warning in 0.68s` en GREEN inicial). En refactorización se ajustó el caso `HS384` con clave de 48 bytes para eliminar la advertencia de PyJWT y se agregó validación/prueba para `iat` futuro, obteniendo: `.venv/bin/python -m pytest tests/unit/identity/test_jwt_token_service.py tests/unit/identity/test_authenticate_user.py tests/unit/identity/test_resolve_identity.py tests/unit/identity/test_authorization.py -v` -> `39 passed in 0.59s`; `.venv/bin/python -m pytest tests/unit/identity/ -v` -> `139 passed in 2.03s`; `.venv/bin/python -m pytest tests/unit/ -v` -> `221 passed, 7 warnings in 2.36s`; y `.venv/bin/python -m pytest -v` (sin `TEST_DATABASE_URL`) -> `222 passed, 17 skipped, 7 warnings in 2.75s` (las 17 omitidas requieren PostgreSQL 17 temporal con `TEST_DATABASE_MARKER`). Se actualizaron `specs/identity/tasks.md` y `specs/identity/README.md` marcando `T-ID-04` como completada.

### Observaciones

Implementación y verificación unitaria/regresión de `T-ID-04` completadas; pendiente de revisión, auditoría y commit por Javier Otero antes de comenzar `T-ID-05`.

---

## ID-013. Ajustes defensivos TDD en PyJWTTokenService y AuthenticateUser (T-ID-04)

- **Fecha:** 2026-12-16 18:45 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, RED / GREEN / revisión)
- **Etapa:** revisión

### Prompt

Realizar antes del commit de `T-ID-04` ajustes defensivos mediante TDD: verificar el manejo en `PyJWTTokenService` de claims temporales `iat` y `exp` con valores no finitos (`NaN`, `±inf`), enteros extremadamente grandes y tipos que provoquen `OverflowError` traduciéndolos a `InvalidTokenError` sin exponer token ni clave; mantener activadas las comprobaciones criptográficas y temporales de PyJWT; revisar y documentar la coherencia entre el reloj inyectable y las validaciones internas de PyJWT evitando esperas artificiales; comprobar que el hash sintético usado por `AuthenticateUser` es válido para `Argon2PasswordHasher` y nunca permite autenticar cuentas inexistentes; y conservar la propagación de errores inesperados. Actualizar `specs/identity/tasks.md`, `specs/identity/README.md` y registrar como `ID-013` en `docs/prompts/identity.md` manteniendo Doxygen, sin comenzar `T-ID-05`, modificar otros módulos ni hacer commits/pushes.

### Respuesta

Se añadieron las pruebas correspondientes en [test_jwt_token_service.py](../../tests/unit/identity/test_jwt_token_service.py) y [test_authenticate_user.py](../../tests/unit/identity/test_authenticate_user.py), reproduciendo en RED un fallo por `OverflowError` no traducido en `exp=10**400` (`1 failed, 45 passed in 0.92s`). Se ajustó [jwt_token_service.py](../../app/identity/adapters/outbound/jwt_token_service.py) para capturar `OverflowError` en `_parse_numeric_date`, `decode_access_token` y validación de `expire_minutes`, y se documentó la coherencia entre el reloj inyectable y las verificaciones `verify_exp`/`verify_iat` de PyJWT. En GREEN y regresión: `.venv/bin/python -m pytest tests/unit/identity/test_jwt_token_service.py tests/unit/identity/test_authenticate_user.py -v` -> `46 passed in 0.79s`; `.venv/bin/python -m pytest tests/unit/identity/ -v` -> `154 passed in 2.31s`; `.venv/bin/python -m pytest tests/unit/ -v` -> `236 passed, 7 warnings in 2.78s`; y `.venv/bin/python -m pytest -v` (sin `TEST_DATABASE_URL`) -> `237 passed, 17 skipped, 7 warnings in 2.65s`. Se actualizaron `specs/identity/tasks.md` y `specs/identity/README.md`.

### Observaciones

Ajustes defensivos de `T-ID-04` verificados; pendiente de revisión final y commit por Javier Otero antes de comenzar `T-ID-05`.

---

## ID-014. Implementación TDD de T-ID-05 (Integración HTTP, Docker Compose y verificación final)

- **Fecha:** 2026-12-16 18:51 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, RED / GREEN / refactor / verificación)
- **Etapa:** GREEN

### Prompt

Completar mediante TDD la tarea `T-ID-05` de Identity & Access en `javier/identity`: implementar [schemas.py](../../app/identity/adapters/inbound/schemas.py) (`ConfigDict(extra="forbid")`), [dependencies.py](../../app/identity/adapters/inbound/dependencies.py) (`OAuth2PasswordBearer`, `Settings` y `Engine` únicos por aplicación, sesión aislada por solicitud, `get_current_user`, `require_admin`, `require_customer`), [error_handlers.py](../../app/identity/adapters/inbound/error_handlers.py) (`detail`, `WWW-Authenticate: Bearer` en `401`, sanitización de `RequestValidationError` y HTTP `500` genérico sin filtrar contraseñas, hashes, tokens, claves cliente ni secretos), [router.py](../../app/identity/adapters/inbound/router.py) (`POST /auth/register` confirmando `commit()` previo a `201` y `POST /auth/token` con no caché), registro centralizado en [app/main.py](../../app/main.py) conservando `/health`, y secuencia de arranque en [docker-compose.yml](../../docker-compose.yml) y [.env.example](../../.env.example). Verificar con [test_auth_http.py](../../tests/integration/identity/test_auth_http.py) sobre PostgreSQL 17 aislado con `TEST_DATABASE_MARKER`, comprobar Alembic (`heads` y `check`), aprobar los 20 criterios `CA-ID-01` a `CA-ID-20` y validar construcción, arranque, reinicio idempotente y persistencia real en un proyecto Docker Compose separado eliminando únicamente los recursos temporales. Actualizar `specs/identity/tasks.md`, `specs/identity/README.md` y registrar como `ID-014`, sin modificar Orders ni Inventory ni realizar commits o pushes.

### Respuesta

Se implementaron los esquemas, manejadores de error sanitizados, dependencias de seguridad y router HTTP de Identity, se integraron junto a `lifespan` en [app/main.py](../../app/main.py), se añadió [wait_for_db.py](../../app/infrastructure/wait_for_db.py) y se configuró la secuencia `wait_for_db` -> `alembic upgrade head` -> `bootstrap_cli` -> `uvicorn` en [docker-compose.yml](../../docker-compose.yml), actualizando [.env.example](../../.env.example). En RED, `.venv/bin/python -m pytest tests/integration/identity/test_auth_http.py -v` sobre PostgreSQL 17 temporal marcado dio `14 failed, 1 warning in 1.50s`. En GREEN y regresión sobre PostgreSQL 17 temporal (`TEST_DATABASE_MARKER`): [test_auth_http.py](../../tests/integration/identity/test_auth_http.py) obtuvo `14 passed, 1 warning in 2.19s`; `tests/unit/identity/ tests/integration/identity/` alcanzó `185 passed, 1 warning in 7.27s`; la suite general `.venv/bin/python -m pytest -v` dio `268 passed, 7 warnings in 6.73s`; y `.venv/bin/alembic heads` (`b21ee5d4c351`) junto con `.venv/bin/alembic check` (`No new upgrade operations detected.`) resultaron limpios. En el entorno Docker Compose aislado `stockflow-id-verify` (puerto `18000`) se comprobó construcción, migración, creación del `ADMIN`, `/health`, `/docs`, `/auth/register`, `/auth/token` e idempotencia tras `docker compose restart db api` conservando UUIDs, hashes Argon2id y acceso HTTP `200`, eliminando luego únicamente dicho stack temporal. Tras detener las instancias temporales, `.venv/bin/python -m pytest tests/unit/ -v` dio `236 passed, 7 warnings in 2.93s` y `.venv/bin/python -m pytest -v` sin `TEST_DATABASE_URL` dio `237 passed, 31 skipped, 7 warnings in 3.11s`. Se marcaron `T-ID-05` como completada en `specs/identity/tasks.md` y las instrucciones de ejecución en `specs/identity/README.md`.

### Observaciones

Módulo Identity & Access (`T-ID-01` a `T-ID-05`) completado y verificado frente a los criterios `CA-ID-01` a `CA-ID-20`; pendiente de auditoría final e integración hacia `develop` bajo autorización de Javier Otero.

---

## ID-015. Ajustes finales TDD de seguridad, calidad de pruebas y portabilidad Docker

- **Fecha:** 2026-12-16 19:05 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, RED / GREEN / revisión)
- **Etapa:** revisión

### Prompt

Antes de cerrar Identity & Access e integrar `javier/identity` en `develop`, realizar ajustes finales mediante TDD: garantizar que errores inesperados de infraestructura no expongan credenciales, hashes, tokens ni URLs en respuestas HTTP ni en logs de la aplicación y Uvicorn, revisando la propagación desde `ServerErrorMiddleware` de Starlette para conservar diagnósticos seguros sin silenciar errores; usar mensajes públicos fijos en la traducción de excepciones de Identity; proteger `RegisterRequest.password` con `SecretStr` preservando su contenido exacto; evitar que `wait_for_db.py` imprima excepciones crudas; añadir prueba de protección de secretos en logs ante fallo de persistencia; verificar rechazo JWT tras modificar realmente el rol en PostgreSQL respetando unicidad de `ADMIN`; sustituir `id(session)` por comprobación determinista con factoría instrumentada y verificar `dispose()` del `Engine` al cierre; comprobar que la imagen Docker ejecuta migraciones, bootstrap y API sin bind mount, mantener coherencia de drivers PostgreSQL entre `DatabaseSettings`, SQLAlchemy y `wait_for_db`, y verificar que configuración o bootstrap inválidos impidan arrancar la API. Repetir la suite completa en PostgreSQL 17 temporal con `TEST_DATABASE_MARKER`, verificar Docker solo con recursos temporales y actualizar `tasks.md`, `README.md` y `ID-015` en `docs/prompts/identity.md` sin commits ni modificaciones a `Orders` o `Inventory`.

### Respuesta

En fase RED se añadieron [test_inbound_security_unit.py](../../tests/unit/identity/test_inbound_security_unit.py) (`15 failed in 0.67s`) y ampliaciones en [test_auth_http.py](../../tests/integration/identity/test_auth_http.py) (`1 failed, 13 deselected, 1 warning in 0.70s` en `test_register_commit_failure_does_not_return_201_or_leak_db_url`). Se protegió `RegisterRequest.password` con `SecretStr` en [schemas.py](../../app/identity/adapters/inbound/schemas.py) y [router.py](../../app/identity/adapters/inbound/router.py); se incorporaron mensajes públicos fijos (`_PUBLIC_IDENTITY_ERROR_MESSAGES`), `SanitizedExceptionMiddleware` y `SanitizedServerError` sin encadenamiento en [error_handlers.py](../../app/identity/adapters/inbound/error_handlers.py), además de `disable_existing_loggers=False` en [alembic/env.py](../../alembic/env.py); y se unificó `SUPPORTED_POSTGRES_DRIVERS` (`postgres`, `postgresql`, `postgresql+psycopg`, `postgresql+psycopg2`) entre [config.py](../../app/infrastructure/config.py), [database.py](../../app/infrastructure/database.py) y [wait_for_db.py](../../app/infrastructure/wait_for_db.py), omitiendo texto crudo de excepciones en stderr. En verificación GREEN sobre PostgreSQL 17 temporal marcado (`TEST_DATABASE_MARKER=3b3f88b1-f6f2-42a9-9af9-fa0e96c3dd49`): `test_inbound_security_unit.py` dio `16 passed in 0.55s`, `test_auth_http.py` dio `14 passed, 1 warning in 2.92s` y la suite completa `.venv/bin/python -m pytest -v` dio `284 passed, 7 warnings in 7.29s`. En Docker aislado sin bind mount (`stockflow-id-nobind`, `Mounts=[]`), la imagen construyó y arrancó ejecutando `wait_for_db`, migraciones, `bootstrap_cli` y API (`200` en `/health`, `/docs`, `/auth/token`; `201` en `/auth/register`), y con `ADMIN_PASSWORD=too-short-pass` falló con código `1` sin arrancar `uvicorn` ni exponer la contraseña; tras eliminar únicamente recursos temporales, `.venv/bin/python -m pytest tests/unit/ -v` dio `252 passed, 7 warnings in 2.68s` y `.venv/bin/python -m pytest -v` sin `TEST_DATABASE_URL` dio `253 passed, 31 skipped, 7 warnings in 2.84s`. Se actualizaron `specs/identity/tasks.md` y `specs/identity/README.md`.

### Observaciones

Auditoría final y ajustes de `T-ID-05` verificados; módulo Identity & Access listo para commits finales e integración de `javier/identity` hacia `develop` bajo autorización de Javier Otero.

---

## ID-016. Integración estructural, consolidación ORM/Alembic y refactorización documental

- **Fecha:** 2026-12-16 19:49 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, integración estructural y auditoría)
- **Etapa:** revisión

### Prompt

Ejecutar la fase de integración estructural y refactorización documental sobre `javier/identity` a partir del merge en curso con `origin/develop`: resolver los conflictos en `alembic/env.py` y `app/main.py` conservando las contribuciones válidas de los tres integrantes; consolidar los modelos ORM sobre la `Base` declarativa compartida y generar la revisión de unión de Alembic entre `b21ee5d4c351` y `4cc759ef12bc` verificando `alembic heads`, `upgrade` y `check` en PostgreSQL 17 aislado; componer FastAPI excluyendo las rutas simuladas de `Orders` y adaptando la prueba de rutas esperadas; refactorizar sistemáticamente a estilo Doxygen los archivos de `Orders` preservando la autoría de Marco Girotto y su lógica sin cambios; auditar los componentes de Gustavo Morales conservando los conformes; corregir `.github/workflows/tests.yml` para Python 3.12 y PostgreSQL 17; ejecutar `compileall` y las suites unitarias e integración por módulo y combinadas; elaborar el diagnóstico funcional de integración y actualizar `memory.md` y `docs/prompts/identity.md` como `ID-016` sin realizar commits, pushes ni finalizar el merge.

### Respuesta

Se resolvieron los conflictos del merge en [alembic/env.py](../../alembic/env.py) y [app/main.py](../../app/main.py), unificando `ProductModel`, `OrderModel`, `OrderItemModel` y `UserModel` sobre la `Base` compartida de [database.py](../../app/infrastructure/database.py) y creando la migración de unión [265d677ad43e_merge_identity_and_inventory_heads.py](../../alembic/versions/265d677ad43e_merge_identity_and_inventory_heads.py). En `app/main.py` se expusieron `GET /health`, `identity_router`, `products_router` e `items_router` (`POST /orders/{order_id}/items` y `POST /orders/{order_id}/confirm`), excluyendo temporalmente `POST /orders`, `GET /orders` y `GET /orders/{order_id}` por usar identidad fija y dobles en memoria; además, se acotó `SanitizedExceptionMiddleware` en [error_handlers.py](../../app/identity/adapters/inbound/error_handlers.py) a rutas `/auth` para no interferir con pruebas existentes de `Inventory`, y se actualizó `test_production_app_exposes_only_expected_routes_and_keeps_health` en [test_auth_http.py](../../tests/integration/identity/test_auth_http.py). Se refactorizaron a estilo Doxygen 24 archivos de Marco Girotto en `app/orders/`, `alembic/versions/` y `tests/unit/orders/` manteniendo su autoría original (y compartida con Gustavo Morales en `models.py`), y se auditaron los componentes y pruebas de Gustavo Morales (`app/inventory/`, `alembic/versions/4cc759ef12bc_create_products.py`, `items.py`, `adapter.py`, `tests/unit/inventory/` y `tests/integration/inventory/`) confirmando cumplimiento previo (limitando cambios a la `Base` compartida en `app/inventory/adapters/outbound/persistence/models.py`). Se corrigió [.github/workflows/tests.yml](../../.github/workflows/tests.yml) para Python 3.12, PostgreSQL 17, `pip check`, `compileall`, Alembic y `pytest`. Sobre PostgreSQL 17 temporal y aislado se verificaron `alembic heads` (`265d677ad43e (head)`), `alembic upgrade head`, `alembic check` (`No new upgrade operations detected.`), `bootstrap_cli`, `tests/integration/identity/` (`31 passed, 5 warnings in 5.06s`), `tests/integration/inventory/` (`16 passed, 9 warnings in 3.49s`) y la suite completa `.venv/bin/python -m pytest -v` (`324 passed, 11 warnings, 19 subtests passed in 10.94s`). Tras detener el contenedor temporal y cerrar los cambios Python, `.venv/bin/python -m compileall -q app tests alembic` terminó con código `0`, y se ejecutaron `.venv/bin/python -m pytest tests/unit/identity/ -v` (`170 passed in 2.20s`), `tests/unit/orders/` (`82 passed, 7 warnings in 0.84s`), `tests/unit/inventory/` (`24 passed, 5 warnings, 19 subtests passed in 0.83s`) y `.venv/bin/python -m pytest -v` sin PostgreSQL (`277 passed, 47 skipped, 7 warnings, 19 subtests passed in 2.68s`). Se actualizó [memory.md](../../memory.md) y se documentó el diagnóstico funcional de brechas pendientes para la siguiente etapa; la ejecución remota en GitHub Actions quedó pendiente de publicación tras revisión humana.

### Observaciones

Merge en curso dejado listo en el árbol de trabajo para auditoría, preparación final en Git (`git add`/`git commit`) y continuación hacia integración funcional bajo autorización de Javier Otero.

---

## ID-017. Corrección TDD de sanitización global, diagnóstico seguro y marcador dinámico en CI

- **Fecha:** 2026-12-16 20:05 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, RED / GREEN / revisión)
- **Etapa:** revisión

### Prompt

Antes de finalizar el merge de `ID-016`, aplicar mediante TDD las siguientes correcciones puntuales sin iniciar la integración funcional de `Orders` e `Inventory` ni realizar commits o pushes: restaurar la sanitización global de excepciones inesperadas en `SanitizedExceptionMiddleware` eliminando la restricción `path.startswith("/auth")`; evitar el registro de rutas crudas controladas por el cliente usando la plantilla de ruta o un identificador seguro de operación; adaptar las pruebas HTTP de `Inventory` que esperaban propagación directa de `IntegrityError` comprobando HTTP `500` genérico, rollback y ausencia de modificaciones parciales sobre la aplicación real sin debilitar la atomicidad ni las pruebas de persistencia; ajustar `.github/workflows/tests.yml` para generar un `TEST_DATABASE_MARKER` único por ejecución en PostgreSQL y `GITHUB_ENV` sin eliminaciones innecesarias sobre una instancia nueva; verificar ausencia de conflictos Git, unicidad del head `265d677ad43e` y preservación de las migraciones originales; ejecutar RED, GREEN, regresión completa en PostgreSQL 17 temporal aislado, compilación Python y validación YAML; y actualizar `memory.md` y `docs/prompts/identity.md` como `ID-017`.

### Respuesta

En fase RED, las dos nuevas pruebas en [test_inbound_security_unit.py](../../tests/unit/identity/test_inbound_security_unit.py) fallaron (`2 failed, 16 passed, 1 warning in 0.90s`) y la versión adaptada de `test_commit_failure` en [test_confirmation.py](../../tests/integration/inventory/test_confirmation.py) falló en PostgreSQL 17 (`1 failed, 6 deselected, 5 warnings in 0.70s`) al propagarse `IntegrityError` crudo y registrarse rutas crudas. En fase GREEN se eliminó la condición `path.startswith("/auth")` en [error_handlers.py](../../app/identity/adapters/inbound/error_handlers.py) y se incorporó `_resolve_safe_operation` para registrar método HTTP validado y `route.path` (o `<unmatched>` si no hay coincidencia de ruta), manteniendo las pruebas directas de `IntegrityError` en `test_stock_writer.py` y `test_product_repository.py` y validando en `test_commit_failure` respuesta HTTP `500` genérica, propagación de `SanitizedServerError` sin `__cause__` y `snapshot == before` en sesión independiente. En [.github/workflows/tests.yml](../../.github/workflows/tests.yml) se sustituyó el marcador fijo por generación dinámica con `uuid.uuid4().hex` registrada tanto en `COMMENT ON DATABASE stockflow_identity_test` como en `GITHUB_ENV`, creando `stockflow_identity_test` e `inventory_test` directamente sin `DROP DATABASE IF EXISTS`. Se validaron `yaml.safe_load` y el AST del script embebido en el workflow, `.venv/bin/python -m compileall -q app tests alembic` (salida `0`), `git ls-files -u` vacío, `git diff --check` limpio, preservación de operaciones en `000000000000` y `508bfd71d702`, y `alembic heads` (`265d677ad43e (head)`), `upgrade head` y `check` (`No new upgrade operations detected.`). En PostgreSQL 17 temporal y aislado pasaron `test_inbound_security_unit.py` (`18 passed, 1 warning in 0.61s`), `tests/integration/identity/` (`31 passed, 5 warnings in 4.20s`), `tests/integration/inventory/` (`16 passed, 9 warnings in 2.96s`) y la suite completa tras reiniciar `inventory_test` limpia (`326 passed, 11 warnings, 19 subtests passed in 11.22s`). Tras detener el contenedor temporal, `tests/unit/` dio `278 passed, 7 warnings, 19 subtests passed in 2.56s` y `.venv/bin/python -m pytest -v` sin PostgreSQL dio `279 passed, 47 skipped, 7 warnings, 19 subtests passed in 2.70s`. Se actualizaron [memory.md](../../memory.md) y este registro.

### Observaciones

Correcciones puntuales verificadas; árbol de trabajo en `javier/identity` listo para auditoría y cierre del merge bajo autorización de Javier Otero.

---

## ID-018. Análisis y especificación de integración funcional (T-INT-01)

- **Fecha:** 2026-12-16 20:22 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, análisis y SDD)
- **Etapa:** spec

### Prompt

Iniciar la fase de integración funcional de StockFlow a partir de `T-INT-01` (autenticación real e infraestructura compartida), conservando las contribuciones de Javier Otero, Gustavo Morales y Marco Girotto sobre el estado integrado tras `b2f1afb`. Inspeccionar las dependencias de Identity, infraestructura SQLAlchemy, routers de Inventory y Orders, adaptadores de persistencia/inventario y pruebas existentes para diagnosticar dependencias provisionales, motores independientes, límites transaccionales y contratos vigentes. Elaborar `specs/integration/spec.md` como especificación común de integración con alcance detallado de `T-INT-01`, criterios de aceptación verificables, alcance excluido explícito, identificación de dependencias de `T-INT-02` a `T-INT-05` sin detallar sus especificaciones y registro de la incidencia remota pendiente de GitHub Actions (`actions/checkout@v4` fallando al descargar el SHA del commit con código `128`) sin clasificarla como fallo de pruebas ni modificar el workflow. No crear `plan.md` ni `tasks.md`, no modificar código funcional ni realizar commits, pushes o merges, y registrar la interacción como `ID-018` en `docs/prompts/identity.md`.

### Respuesta

Se inspeccionaron [dependencies.py](../../app/identity/adapters/inbound/dependencies.py), [database.py](../../app/infrastructure/database.py), [router.py](../../app/inventory/adapters/inbound/http/router.py), [items.py](../../app/orders/adapters/inbound/http/items.py), [router.py](../../app/orders/adapters/inbound/http/router.py), [repository.py](../../app/orders/adapters/outbound/persistence/repository.py), [adapter.py](../../app/orders/adapters/outbound/inventory/adapter.py), [main.py](../../app/main.py) y las suites de prueba de los tres módulos. Se identificaron como brechas principales para `T-INT-01` la autenticación provisional mediante `get_verifier`/`current_actor` en Inventory y `customer_id` en `items.py` (sin validar existencia en `users`, `is_active` ni rol vigente en PostgreSQL), el `Engine` independiente `@lru_cache get_engine()` leyendo `os.environ["DATABASE_URL"]` directamente sin usar `app.state` ni `hide_parameters=True`, y las pruebas de integración de Inventory acopladas a JWT sintéticos en [conftest.py](../../tests/integration/inventory/conftest.py). Se creó [specs/integration/spec.md](../../specs/integration/spec.md) en estado de propuesta con el diagnóstico técnico, los requisitos `RF-INT-01` a `RF-INT-07`, requisitos no funcionales, reglas de negocio, criterios de aceptación `CA-INT-01` a `CA-INT-12`, dependencias hacia `T-INT-02`–`T-INT-05`, alcance excluido, el registro de la incidencia `INC-CI-01` (`actions/checkout@v4`, código `128`) y cuatro decisiones propuestas para aprobación humana antes de pasar a `plan.md`. No se modificó código funcional ni archivos de CI.

### Observaciones

Pendiente de revisión y aprobación humana de `specs/integration/spec.md` y de las decisiones propuestas antes de redactar `specs/integration/plan.md`.

---

## ID-019. Ajuste de especificación y plan técnico de integración funcional (T-INT-01)

- **Fecha:** 2026-12-16 20:32 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, SDD / planificación)
- **Etapa:** plan

### Prompt

Aprobar la especificación de integración funcional y las cuatro decisiones técnicas de `ID-018` con precisiones específicas, y elaborar exclusivamente la planificación técnica de `T-INT-01` sin crear `tasks.md`, sin modificar código funcional ni realizar commits o pushes. Ajustar `specs/integration/spec.md` para marcarla aprobada; conservar `RNF-05` como persistencia tras reinicio y vincular la confirmación previa a respuestas exitosas con `RNF-03`; no declarar `RN-06` completamente satisfecha ni presuponer la existencia de `tax_rate` en el catálogo; precisar que el bloqueo y descuento de existencias corresponden a la confirmación de pedidos; diferenciar fallos de commit con rollback garantizado de pérdidas de conexión con resultado incierto; y verificar todos los identificadores de requisitos y reglas de negocio. Elaborar `specs/integration/plan.md` detallando arquitectura objetivo, reutilización de `require_admin`, `get_current_user`, `require_customer`, `get_session_factory` y `session_scope`, eliminación de `get_verifier`/`current_actor`/`bearer`/`get_engine`, ciclo de vida de `Engine`/sesiones, límites transaccionales con `scope="function"`, manejo de excepciones, estrategia de pruebas reales con PostgreSQL 17, investigación y solución del reinicio de `inventory_test` observado en `ID-017`, riesgos, secuencia TDD y trazabilidad hacia `CA-INT-01`–`CA-INT-12`. Registrar la interacción como `ID-019`.

### Respuesta

Se actualizó [specs/integration/spec.md](../../specs/integration/spec.md) al estado **aprobada**, incorporando las decisiones adoptadas y las precisiones solicitadas sobre `RNF-03`, `RNF-05`, `RN-06`, alcance de `tax_rate`, diferenciación de bloqueo/descuento entre `/items` y `/confirm` y distinción entre rollback garantizado ante fallos controlados y pérdida de conexión en el cierre del commit. Se creó [specs/integration/plan.md](../../specs/integration/plan.md) en estado de propuesta cubriendo arquitectura objetivo, archivos a modificar en `Inventory`, `Orders` (`items.py`) y pruebas, compatibilidad de `session_scope` con `scope="function"` separando sesión de identidad y transacción de escritura, estrategia de pruebas HTTP reales con `create_app()` y `POST /auth/token` (incluyendo expiración determinista por reloj, usuarios eliminados sin referencias FK, inactivos, cambio de rol y concurrencia), la explicación y solución mediante esquema temporal aislado para `test_product_repository.py::test_catalog_lifecycle` (evitando recrear `inventory_test`), trazabilidad completa de `CA-INT-01` a `CA-INT-12`, secuencia TDD y matriz de riesgos.

### Observaciones

Pendiente de revisión y aprobación humana de `specs/integration/plan.md` antes de generar `tasks.md` e iniciar la fase TDD de `T-INT-01`.

---

## ID-020. Implementación y verificación integral de T-INT-01 (Identity real e infraestructura compartida)

- **Fecha:** 2026-12-16 20:45 -04:00
- **Agente:** Antigravity (Gemini 4 Hydrogen, tasks / RED / GREEN / regresión)
- **Etapa:** GREEN

### Prompt

Aprobar el plan técnico de `ID-019` y completar íntegramente `T-INT-01` siguiendo `specs/integration/spec.md` y `specs/integration/plan.md` sin adelantar `T-INT-02`–`T-INT-05` ni realizar commits o pushes: generar primero `specs/integration/tasks.md` y ejecutar TDD completo conectando Inventory y las escrituras publicadas de Orders a `Identity` real, eliminando los verificadores provisionales y el `Engine` independiente de Inventory, reutilizando `get_session_factory` y `session_scope`, migrando las pruebas HTTP integradas hacia usuarios reales y JWT emitidos por `POST /auth/token`, aislando `test_catalog_lifecycle` por esquema temporal, verificando `CA-INT-01` a `CA-INT-12` con doble ejecución consecutiva de Inventory sin recrear su base y regresión completa en PostgreSQL 17 aislado, cerrando `T-INV-14` si se demuestra su cumplimiento y actualizando `memory.md` y `docs/prompts/identity.md` (`ID-020`).

### Respuesta

Se aprobó [plan.md](../../specs/integration/plan.md), se generó [tasks.md](../../specs/integration/tasks.md) (`T-INT-01-A` a `T-INT-01-D`) y se completó la implementación mediante ciclos TDD. En `T-INT-01-A`, la doble corrida de [test_product_repository.py](../../tests/integration/inventory/test_product_repository.py) reprodujo RED en la segunda pasada (`1 failed, 5 warnings in 0.17s` por tablas residuales en `public`) y pasó en GREEN tras aislar `test_catalog_lifecycle` en esquema temporal `inv_lifecycle_<uuid>` (`1 passed` y `1 passed` consecutivos sin recrear `inventory_test`). En `T-INT-01-B`/`T-INT-01-C`, tras migrar [test_products_http.py](../../tests/unit/inventory/test_products_http.py) y la suite integrada en `tests/integration/inventory/` (`conftest.py`, `test_products.py`, `test_order_items.py`, `test_confirmation.py`, `test_concurrency.py`) a usuarios reales y `POST /auth/token`, la ejecución RED falló en unitarias (`1 failed, 1 passed, 5 warnings in 0.71s`) e integración (`6 failed, 2 passed, 5 warnings, 6 errors in 6.37s`). Se conectaron [items.py](../../app/orders/adapters/inbound/http/items.py) a `require_customer` y `get_session_factory` + `session_scope`, y [router.py](../../app/inventory/adapters/inbound/http/router.py) a `require_admin`, `get_current_user` y `get_session_factory` + `session_scope`, eliminando `get_verifier`, `Verifier`, `current_actor`, `bearer` duplicado y `get_engine()`. En GREEN pasaron `test_products_http.py` (`2 passed, 5 warnings in 0.88s`), dos corridas consecutivas de `tests/integration/inventory/` sin recrear `inventory_test` (`19 passed, 9 warnings in 11.10s` y `19 passed, 9 warnings in 10.66s`), la suite completa sobre PostgreSQL 17 aislado (`329 passed, 11 warnings, 19 subtests passed in 17.44s`), `compileall` (salida `0`), verificación de ausencia de hooks provisionales y de independencia hexagonal de núcleos; tras detener el contenedor temporal, `tests/unit/` dio `278 passed, 7 warnings, 19 subtests passed in 2.58s` y `pytest -v` sin PostgreSQL dio `279 passed, 50 skipped, 7 warnings, 19 subtests passed in 3.07s`. Se cerraron `T-INT-01-A`–`T-INT-01-D`, `T-INV-14` en [RN-08/task.md](../../specs/inventory/RN-08/task.md) y [inventory/README.md](../../specs/inventory/README.md), y se actualizó [memory.md](../../memory.md).

### Observaciones

`T-INT-01` completada y `CA-INT-01` a `CA-INT-12` verificados; pendiente auditoría humana, commit/push autorizado y avance hacia `T-INT-02` e incidencia `INC-CI-01`.

---

## ID-021. Finalización funcional de StockFlow (`T-INT-02`, `T-INT-03` y `T-INT-04`)

- **Fecha:** 2026-12-16 21:06 -04:00
- **Agente:** Antigravity (ejecutor SDD + TDD)
- **Etapa:** spec / plan / tasks / RED / GREEN / refactor / regresión

### Prompt
Completar en `javier/identity` la finalización funcional de StockFlow correspondiente a `T-INT-02`, `T-INT-03` y `T-INT-04`, actualizando previamente `specs/integration/spec.md`, `plan.md` y `tasks.md` antes de implementar cada bloque mediante TDD sin adelantar `T-INT-05` ni realizar commits o pushes. Consolidar `Orders` (`POST /orders`, `GET /orders`, `GET /orders/{order_id}`) con `Identity` real, sesión compartida, consulta global para `ADMIN` y eliminación de repositorios e identidades simuladas del código productivo; obtener `unit_price` desde el catálogo de `Inventory` mediante puerto hexagonal, prohibir `unit_price` y `tax_rate` enviados por el cliente, aplicar `RN-06` en `Decimal` sin impuestos adicionales, preservar el precio histórico en incrementos y validar stock acumulado en `DRAFT` junto a rangos válidos en PostgreSQL; incorporar una nueva migración Alembic con verificación no destructiva de huérfanos y clave foránea `order_items.product_id -> products.id`, unificar timestamps UTC en `Orders`, estandarizar errores `RNF-10`, corregir referencias vivas de sesiones en `test_shared_engine_lifecycle_and_session_isolation_across_modules` y completar pruebas E2E y matriz de autenticación inválida sobre la API real.

### Respuesta
Actualizados `specs/integration/spec.md`, `specs/integration/plan.md` y `specs/integration/tasks.md` antes de implementar cada bloque. En `T-INT-02` (RED: `2 failed, 6 passed in 0.06s` unitarias y `1 failed` HTTP; GREEN: `84 passed, 5 warnings in 0.84s` en `tests/unit/orders/` y `1 passed` en `test_orders_crud_and_role_permissions_integration`) se consolidaron las rutas de pedidos en `app/orders/adapters/inbound/http/router.py` y `app/main.py`, se incorporó `list_all()` y autorización `ADMIN` solo lectura en `app/orders/application/use_cases.py`, y se retiró `in_memory_stock.py` de producción trasladando el doble a `tests/unit/orders/fakes.py`. En `T-INT-03` (RED: `18 failed, 22 passed, 5 warnings, 4 subtests passed in 1.14s`; GREEN: `112 passed, 1 warning, 25 subtests passed in 1.13s` y `15 passed, 1 warning in 8.74s` en integración) se añadió consulta autoritativa de precio vía `StockReader.get_price`, `AvailabilityService.get_unit_price` e `InventoryPort.get_unit_price`, se prohibieron `unit_price`/`tax_rate` en `AddItemRequest`, se aplicó `RN-06` sin impuestos extra preservando snapshots históricos y demanda acumulada en `DRAFT`, y se corrigió `test_shared_engine_lifecycle_and_session_isolation_across_modules` para retener las instancias `Session` vivas durante la comprobación. En `T-INT-04` (RED: `1 failed, 5 passed` unitarias y `3 failed, 7 passed` integración) se generó la migración `alembic/versions/ece841d6ab2e_add_orders_products_integrity_.py` posterior a `265d677ad43e` con detección no destructiva de huérfanos, FK `order_items.product_id -> products.id` y restricciones `CHECK`, se unificaron timestamps UTC en `Orders`, se completó la sanitización en `app/identity/adapters/inbound/error_handlers.py` y se añadieron la matriz de autenticación inválida y el flujo E2E completo en `tests/integration/inventory/test_orders_e2e.py`. Verificaciones finales: `alembic heads` (`ece841d6ab2e (head)`), `alembic upgrade head`, `alembic check` (`No new upgrade operations detected.`), `compileall` en cero, búsqueda limpia sin símbolos provisionales ni dependencias externas en `domain/`/`application/`, doble corrida consecutiva de `tests/integration/inventory/ -v` (`21 passed, 1 warning in 12.14s` y `21 passed, 1 warning in 13.64s`), suite completa sobre PostgreSQL 17 aislado (`337 passed, 1 warning, 25 subtests passed in 18.47s`), unitarias (`284 passed, 1 warning, 25 subtests passed in 2.65s`) y suite local sin PostgreSQL (`285 passed, 52 skipped, 1 warning, 25 subtests passed in 2.54s`). Contenedor temporal detenido.

### Observaciones

`T-INT-02`, `T-INT-03` y `T-INT-04` completadas (`CA-INT-13` a `CA-INT-22` verificados); pendientes `T-INT-05`, incidencia remota `INC-CI-01`, revisión humana y commit/push autorizado.

---

## ID-022. Cierre de T-INT-05, auditoría final, Docker Compose aislado y preparación de CI

- **Fecha:** 2026-12-16 22:14 -04:00
- **Agente:** Antigravity (cierre final SDD + TDD)
- **Etapa:** RED / GREEN / verificación Docker / auditoría / documentación de entrega

### Prompt
Completar `T-INT-05` como fase final de StockFlow en `javier/identity` sin realizar commits, pushes ni merges: aplicar las correcciones finales de auditoría (suma de cantidad acumulada considerando todas las líneas existentes incluyendo duplicadas históricas, precios positivos finitos y representables en PostgreSQL en dominio y persistencia bloqueando especialmente `NaN`, verificación directa de restricciones `CHECK` y claves foráneas, y corrección de encabezados desactualizados como `app/main.py` conservando migraciones originales, datos y autorías); validar el despliegue completo en Docker Compose aislado sin depender de montajes de código ni servicios externos de IA (imagen, PostgreSQL 17, migraciones, bootstrap idempotente de `ADMIN`, Swagger/OpenAPI, `/health`, flujo HTTP completo, persistencia tras reinicio y rechazo seguro de configuraciones inválidas sin tocar recursos preexistentes); atender `INC-CI-01` en `.github/workflows/tests.yml` mediante checkout por referencias existentes y verificación estricta de SHA sin declararlo resuelto en remoto hasta su ejecución en GitHub Actions; ejecutar auditoría de aceptación frente a `specs/requirements.md`, regresión completa, concurrencia, `alembic heads`/`upgrade`/`check` y `compileall`; actualizar `README.md`, `docs/architecture.md`, `specs/integration/`, `memory.md` y registrar `ID-022` en `docs/prompts/identity.md`.

### Respuesta
Se ejecutaron las correcciones finales mediante TDD: en RED fallaron las nuevas pruebas unitarias (`13 failed, 18 passed, 1 warning, 15 subtests passed in 1.00s`) y la verificación PostgreSQL de restricciones `CHECK` (`4 failed, 1 passed, 1 deselected, 1 warning, 4 subtests passed in 0.74s` al aceptar PostgreSQL `'NaN'::numeric > 0`). Se corrigió `AddItemToOrderUseCase` en `app/orders/application/use_cases.py` para sumar todas las líneas del mismo producto, se reforzó la validación de `Decimal` finito/positivo/representable en `Numeric(12, 2)` en `Product` (`app/inventory/domain/entities.py`), `OrderItem` (`app/orders/domain/entities.py`), modelos ORM y migración `alembic/versions/ece841d6ab2e_add_orders_products_integrity_.py` (`> 0 AND <> 'NaN'::numeric AND <= 9999999999.99`), pasando las pruebas unitarias (`28 passed, 1 warning, 18 subtests passed in 0.87s`) y directas de FK/`CHECK` en `tests/integration/inventory/test_product_repository.py` (`2 passed, 1 warning, 10 subtests passed in 0.69s`). Se actualizó el encabezado de `app/main.py` y se retiraron los servicios externos de IA y el montaje `.:/app` de `docker-compose.yml`. En verificación Docker Compose aislada (`stockflow-final-verify`, `Mounts == []`) se comprobaron build, PostgreSQL 17, `alembic upgrade head` (`ece841d6ab2e`), `bootstrap_cli` idempotente, `/health`, `/docs`, `/openapi.json`, flujo HTTP E2E completo, persistencia tras `restart db api`, pruebas unitarias dentro del contenedor (`295 passed, 2 warnings, 30 subtests passed in 3.57s`), logs sin secretos y rechazo seguro (código `1`) ante `ADMIN_PASSWORD="too-short"` y `JWT_SECRET_KEY="too-short-jwt-key"`, limpiando luego únicamente el stack temporal. Para `INC-CI-01` se identificó que el repositorio usa formato de objetos `sha256` y se actualizó `.github/workflows/tests.yml` con inicialización `sha256`, fetch de referencias existentes y verificación `HEAD == github.sha` (validado en YAML, `bash -n` y simulación local contra `b2f1afb6...`, manteniendo `INC-CI-01` pendiente de ejecución remota). En auditoría final se verificaron `alembic heads` (`ece841d6ab2e (head)`), `upgrade head`, `check` (`No new upgrade operations detected.`), `compileall`, ausencia de símbolos provisionales, secretos o archivos temporales y aislamiento hexagonal; doble corrida consecutiva de `tests/integration/inventory/ -v` (`21 passed, 1 warning, 10 subtests passed in 12.34s` y `21 passed, 1 warning, 10 subtests passed in 12.62s`); suite completa en PostgreSQL 17 aislado (`348 passed, 1 warning, 40 subtests passed in 19.21s`); unitarias (`295 passed, 2 warnings, 30 subtests passed`); y suite local sin PostgreSQL (`296 passed, 52 skipped, 1 warning, 30 subtests passed in 2.95s`). Actualizados `README.md`, `docs/architecture.md`, `specs/integration/spec.md`, `plan.md`, `tasks.md`, `memory.md` y este registro.

### Observaciones

`T-INT-05` completada (`CA-INT-23` y `CA-INT-24` verificados); pendientes revisión humana, autorización de commit/push y confirmación remota de `INC-CI-01` en GitHub Actions.
