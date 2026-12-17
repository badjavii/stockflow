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

Completar la auditoría e integración de `javier/identity` hacia `develop` y abordar posteriormente la etapa de integración funcional entre módulos:

1. Sustituir los verificadores de identidad provisionales y factorías `Engine` locales de Inventory (`T-INV-14`) y `items.py` por `get_current_user`, `require_admin`, `require_customer` y la infraestructura SQLAlchemy compartida.
2. Habilitar las rutas `POST /orders`, `GET /orders` y `GET /orders/{order_id}` con repositorio real, `InventoryAdapter`, identidad autenticada y soporte para consulta administrativa global (`RF-09`) separada de operaciones exclusivas de cliente (`RN-ID-07`).
3. Resolver los hallazgos funcionales detectados durante la integración estructural: toma de precios autoritativos desde `products` en `POST /orders/{order_id}/items`, validación de cantidad acumulada al incrementar ítems existentes, clave foránea `order_items.product_id -> products.id`, unificación de marcas temporales UTC conscientes de zona horaria y estandarización del manejo sanitizado de errores HTTP en todos los módulos.

### Avance por módulo
- **Identity & Access (Javier Otero)**: `T-ID-01` a `T-ID-05` completadas y auditadas; 172 pruebas unitarias y 31 pruebas de integración sobre PostgreSQL 17 verificadas (incluyendo sanitización global de excepciones inesperadas y registros sin rutas crudas de cliente).
- **Inventory (Gustavo Morales)**: `T-INV-01` a `T-INV-13` completadas (13/14); 24 pruebas unitarias y 16 pruebas de integración verificadas (incluyendo HTTP 500 genérico y rollback ante fallo de commit sin debilitar pruebas de persistencia). Pendiente `T-INV-14` (conexión real con dependencias de Identity e infraestructura compartida).
- **Orders (Marco Girotto / integración Gustavo Morales)**: 82 pruebas unitarias verificadas tras refactorización documental Doxygen manteniendo autorías originales. `items_router` (`POST /orders/{order_id}/items`, `POST /orders/{order_id}/confirm`) integrado en `app/main.py` con persistencia y bloqueo pesimista; rutas simuladas `POST /orders`, `GET /orders` y `GET /orders/{order_id}` excluidas temporalmente de `app/main.py`.

## Última verificación

Durante la integración estructural sobre `javier/identity` (merge en curso con `origin/develop`) se consolidaron `alembic/env.py`, `app/main.py`, la `Base` declarativa compartida (`app/infrastructure/database.py`), la revisión de unión Alembic `265d677ad43e` (`(b21ee5d4c351, 4cc759ef12bc)`), la sanitización global de excepciones inesperadas y diagnósticos sin rutas crudas en `SanitizedExceptionMiddleware`, y la generación dinámica de `TEST_DATABASE_MARKER` en `.github/workflows/tests.yml`.

Verificaciones ejecutadas sobre la base de código consolidada:
- ✅ `.venv/bin/python -m compileall -q app tests alembic` (código de salida `0`), validez YAML y sintaxis Python de `.github/workflows/tests.yml`, y ausencia de conflictos Git pendientes (`git ls-files -u` vacío y `git diff --check` limpio).
- ✅ Alembic sobre PostgreSQL 17 aislado (`stockflow_ci_migrate`): `alembic heads` (`265d677ad43e (head)`), `alembic upgrade head` y `alembic check` (`No new upgrade operations detected.`), conservando las operaciones de las migraciones originales.
- ✅ Suite completa contra PostgreSQL 17 temporal y aislado: `326 passed, 11 warnings, 19 subtests passed in 11.22s` (`31 passed` en `tests/integration/identity/`, `16 passed` en `tests/integration/inventory/`, más unitarias y salud HTTP).
- ✅ Pruebas unitarias tras cierre (`tests/unit/`): `278 passed, 7 warnings, 19 subtests passed in 2.56s`; suite sin PostgreSQL externo: `279 passed, 47 skipped, 7 warnings, 19 subtests passed in 2.70s`.
- ⚠️ Ejecución de `.github/workflows/tests.yml` en GitHub Actions pendiente hasta publicar los cambios integrados.

Actualizar esta memoria al integrar hitos, sin duplicar el seguimiento de tareas.
