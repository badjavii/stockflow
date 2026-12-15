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
