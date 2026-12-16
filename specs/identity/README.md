# identity

Responsabilidad: Javier Otero (badjavii); RF-01 a RF-04.

## Documentos SDD y avance de tareas

- [spec.md](spec.md): especificación aprobada (`CA-ID-01` a `CA-ID-20`).
- [plan.md](plan.md): plan de implementación aprobado y alineado con `users` y Alembic en `develop`.
- [tasks.md](tasks.md):
  - `T-ID-01` (Dominio y contratos): completada y verificada (`34 passed` en pruebas de dominio/contratos).
  - `T-ID-02` (Infraestructura y persistencia): completada y verificada (`67 passed` en unitarias Identity; `10 passed` en PostgreSQL 17 aislado; migración `b21ee5d4c351`; `160 passed` en regresión completa con BD aislada).
  - `T-ID-03` (Registro e inicialización): completada y verificada (`100 passed` en unitarias Identity; `17 passed` en PostgreSQL 17 temporal aislado; `182 passed` en unitarias totales; `200 passed` en suite completa con BD aislada).
  - `T-ID-04` (Autenticación y autorización): completada y verificada (`46 passed` en pruebas de JWT y autenticación; `154 passed` en unitarias Identity; `236 passed` en unitarias totales; `237 passed, 17 skipped` en suite completa sin PostgreSQL).
  - `T-ID-05` (Integración HTTP, Docker Compose y verificación integral): completada y verificada (`16 passed` en seguridad/drivers inbound; `14 passed` en HTTP sobre PostgreSQL 17 aislado; `284 passed` en suite completa con PostgreSQL 17 aislado; `252 passed` en unitarias totales; `253 passed, 31 skipped` sin BD externa; persistencia tras reinicio, imagen portable sin bind mount y bloqueo ante bootstrap inválido verificados en Docker Compose).

## Endpoints y contratos exportados

- `POST /auth/register`: registro público exclusivo de `CUSTOMER` (HTTP `201`), rechazo de campos extra/rol (`422`), duplicados (`409`).
- `POST /auth/token`: autenticación OAuth2 por formulario (`username` como correo, `password`) con emisión JWT `HS256` (`200`, `Cache-Control: no-store`, `Pragma: no-cache`) y rechazo uniforme `401` (`WWW-Authenticate: Bearer`).
- Dependencias FastAPI reutilizables en [dependencies.py](../../app/identity/adapters/inbound/dependencies.py): `get_current_user` (retorna `AuthenticatedUser(user_id, role)`), `require_admin` y `require_customer`.

## Configuración y ejecución reproducible en Docker Compose

1. Copiar [.env.example](../../.env.example) a `.env` (no versionar `.env`) y definir credenciales PostgreSQL (`POSTGRES_PASSWORD`, `DATABASE_URL`), clave aleatoria `JWT_SECRET_KEY` (mínimo 32 bytes) y bootstrap administrativo (`ADMIN_EMAIL`, `ADMIN_PASSWORD` de 15–128 caracteres).
2. Levantar `db` y `api`: el servicio `api` ejecuta secuencialmente `python -m app.infrastructure.wait_for_db`, `alembic upgrade head`, `python -m app.identity.adapters.inbound.bootstrap_cli` y `uvicorn app.main:app` (la imagen incluye el código, `alembic.ini` y `alembic/`, por lo que funciona con o sin bind mount local; si falla la migración o el bootstrap, la API no arranca).
3. Verificar persistencia e idempotencia tras reinicio:
   - Registrar un cliente vía `POST /auth/register` y autenticar `ADMIN` y `CUSTOMER` vía `POST /auth/token`.
   - Reiniciar con `docker compose restart db api` y comprobar que `bootstrap_cli` conserva la cuenta existente sin duplicar `ADMIN`, que los UUIDs y hashes Argon2id permanecen intactos en `users` y que ambas cuentas vuelven a autenticarse con HTTP `200`.

Estado del módulo: implementación, auditoría final y verificación completadas (`CA-ID-01` a `CA-ID-20`), listo para commit e integración de `javier/identity` hacia `develop`.
