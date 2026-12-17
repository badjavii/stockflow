# Memoria

## Estado general

StockFlow dispone de una línea base común aprobada para el desarrollo: identidad visual, organización modular, flujo Git, constitución, requisitos, contratos generales de arquitectura, convenciones y registro de interacciones asistidas por IA.

La configuración técnica incluye Python 3.12, FastAPI, PostgreSQL 17, SQLAlchemy, Psycopg, Alembic, PyJWT, pwdlib y Pytest; requirements.txt, Dockerfile, docker-compose.yml, .env.example, .gitignore y .dockerignore; paquetes Python con `__init__.py`; y un punto de entrada HTTP con una prueba inicial para GET /health.

## Equipo y responsabilidades

| Integrante | GitHub | Rama | Módulo |
| --- | --- | --- | --- |
| Javier Otero | badjavii | javier/identity | Identity & Access y coordinación técnica |
| Gustavo Morales | gusmocex4 | gustavo/inventory | Inventory |
| Marco Girotto | Marco098765 | marco/orders | Orders |

develop concentra la integración y main se reserva para la entrega estable. Las ramas activas comparten la configuración común.

## Acuerdos vigentes

- Monolito modular con arquitectura hexagonal; núcleo independiente de FastAPI y de la persistencia.
- Contratos generales de identidad, inventario y confirmación transaccional aprobados como base de diseño. Las firmas concretas y decisiones de implementación se precisan en los planes de módulo.
- SDD con revisión de spec.md, plan.md y tasks.md antes de la implementación; TDD con evidencia de RED, GREEN y refactorización cuando corresponda.
- Una rama por integrante, commits por hitos y revisión cruzada mediante PR hacia develop.
- Registro de prompts y respuestas por módulo según AGENTS.md, sin código fuente y con decisiones humanas verificables.
- Documentación del código Python en español siguiendo el estilo Doxygen de docs/conventions.md; no añadir encabezados a `__init__.py` vacíos.
- Entorno de ejecución local con Docker Compose y servicios api y db.

## Siguiente etapa

Completada la integración funcional y cierre final de StockFlow (**T-INT-01** a **T-INT-05** en `specs/integration/tasks.md`), queda pendiente únicamente la revisión humana final, autorización de commit/push y validación remota del pipeline CI:

1. **Incidencia remota `INC-CI-01`:** Confirmar la ejecución exitosa del workflow actualizado en `.github/workflows/tests.yml` (checkout mediante referencias existentes con soporte `sha256` y verificación estricta de `github.sha`) una vez autorizado el push hacia GitHub.

### Avance por módulo
- **Identity & Access (Javier Otero)**: `T-ID-01` a `T-ID-05` completadas y auditadas; sanitización global de errores ampliada a todos los módulos y bootstrap idempotente verificado tras reinicio en Docker Compose.
- **Inventory (Gustavo Morales)**: `T-INV-01` a `T-INV-14` completadas (**14/14**); precio autoritativo vía `StockReader.get_price` / `AvailabilityService.get_unit_price`, validación estricta de precios finitos representables en `Numeric(12, 2)` (`ck_products_price_positive` excluyendo `NaN`) y `21` pruebas de integración en PostgreSQL 17 verificadas en doble corrida consecutiva.
- **Orders (Marco Girotto / integración final T-INT-02..05)**: router consolidado (`POST /orders`, `GET /orders`, `GET /orders/{order_id}`, `POST /orders/{order_id}/items`, `POST /orders/{order_id}/confirm`) con `Identity` real, sesión compartida, consulta global `ADMIN` (`RF-09`), precios autoritativos desde catálogo, `RN-06` en `Decimal` sin impuestos extra, acumulación sobre todas las líneas del mismo producto (incluyendo duplicadas históricas), validación de precios finitos (`ck_order_items_unit_price_positive` excluyendo `NaN`), timestamps UTC conscientes y migración `ece841d6ab2e`.

## Última verificación

En **T-INT-05** (`specs/integration/spec.md`, `specs/integration/plan.md`, `specs/integration/tasks.md`) se ejecutaron las correcciones finales de auditoría, limpieza de `docker-compose.yml` y `app/main.py`, actualización local de `.github/workflows/tests.yml`, despliegue completo aislado en Docker Compose sin montajes ni servicios de IA y verificación total de aceptación.

Verificaciones ejecutadas sobre el estado final de `T-INT-05`:
- ✅ Migraciones Alembic: `alembic heads` → `ece841d6ab2e (head)` (`down_revision = "265d677ad43e"`), `alembic upgrade head` y `alembic check` (`No new upgrade operations detected.`).
- ✅ `.venv/bin/python -m compileall -q app tests alembic` (código `0`), sin símbolos provisionales en `app/` ni dependencias prohibidas en `domain/` y `application/`, y sin archivos `.env`, `.db`, `.sqlite`, `.log` o `.tmp` en el árbol de trabajo.
- ✅ Docker Compose aislado (`stockflow-final-verify`, `Mounts == []`, solo `db` PostgreSQL 17 y `api`): build, migraciones, `bootstrap_cli`, `/health`, `/docs`, `/openapi.json`, flujo HTTP E2E real, persistencia e idempotencia tras `restart db api`, pruebas unitarias en contenedor (`295 passed, 2 warnings, 30 subtests passed in 3.57s`), rechazo seguro (salida `1`) ante configuraciones inválidas sin arrancar Uvicorn ni filtrar secretos.
- ✅ Doble corrida consecutiva de `tests/integration/inventory/ -v` sin recrear `inventory_test`: `21 passed, 1 warning, 10 subtests passed in 12.34s` y `21 passed, 1 warning, 10 subtests passed in 12.62s`.
- ✅ Suite completa contra PostgreSQL 17 temporal y aislado: `348 passed, 1 warning, 40 subtests passed in 19.21s`.
- ✅ Pruebas unitarias (`tests/unit/ -v`): `295 passed, 2 warnings, 30 subtests passed`; suite local sin PostgreSQL externo (`.venv/bin/python -m pytest -v`): `296 passed, 52 skipped, 1 warning, 30 subtests passed in 2.95s`.
- ⚠️ Incidencia pendiente `INC-CI-01`: `.github/workflows/tests.yml` actualizado y validado localmente (`YAML`, `bash -n` y simulación con repositorio `sha256` sobre `b2f1afb6...`); no se declara resuelto en remoto hasta completar una ejecución exitosa en GitHub Actions tras el push autorizado.

Actualizar esta memoria al integrar hitos, sin duplicar el seguimiento de tareas.
