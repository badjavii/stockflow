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

Cada integrante analiza los requisitos de su módulo, elabora y revisa su especificación, define el plan y las tareas, e implementa mediante TDD. Coordinar en el equipo los contratos concretos, las sesiones de persistencia y los cambios en infraestructura compartida. El avance de cada módulo se mantiene en su tasks.md.

### Avance por módulo
- **Orders (Marco Girotto)**: Documentos SDD completados. Implementación del módulo con adaptadores simulados, según la evidencia aportada por Marco:
  - **Dominio**: T-ORD-01 (cálculo total con snapshots, RN-06), T-ORD-02 (transiciones confirmación, RN-02, RN-05) → 8 tests PASSED.
  - **Aplicación**: T-ORD-03 (rollback stock insuficiente, RN-03), T-ORD-04 (confirmación exitosa, RN-04), T-ORD-08 (crear pedido), T-ORD-09 (agregar ítem con snapshot), T-ORD-10 (consultar pedido), T-ORD-11 (listar pedidos) → 22 tests PASSED.
  - **Persistencia**: T-ORD-06 (modelos + mapper UUID PK/FK), T-ORD-07 (repositorio SQLAlchemy) → 26 tests PASSED.
  - **Fake Inventory**: T-ORD-08 (InMemoryStock) → 7 tests PASSED, compensación todo-o-nada.
  - **HTTP**: T-ORD-05/T-ORD-12 (router FastAPI: confirmación + CRUD completo) → 19 tests PASSED, mapeo excepciones → códigos HTTP.
  - **Suite total**: 83/83 tests PASSED (1 bootstrap + 12 dominio + 22 aplicación + 26 persistencia + 7 fake + 19 HTTP).
  - **`tasks.md`**: T-ORD-01 a T-ORD-12 marcados como completados.
- **Identity (Javier Otero)**: Especificación publicada en su rama; plan en revisión local.
- **Inventory (Gustavo Morales)**: Pendiente de especificación.

## Última verificación

Marco reporta **83/83 tests PASSED** en su entorno. El PR #5 se integró en develop como base de integración; CI falló en checkout antes de ejecutar dependencias, migraciones y pruebas. No se acredita una ejecución independiente. Endpoints implementados:
- ✅ POST /orders (crear en DRAFT)
- ✅ POST /orders/{id}/items (agregar ítem con snapshot RN-01, validación cantidad>0)
- ✅ GET /orders/{id} (consultar propio RN-07)
- ✅ GET /orders (listar propios RN-07)
- ✅ POST /orders/{id}/confirm (confirmar todo-o-nada con compensación)

Pendientes:
- ⚠️ Adaptador real de Inventory (coordinación con Gustavo Morales).
- ✅ Migración Alembic generada (`alembic/versions/508bfd71d702_create_orders_tables.py`), revisada y aplicada. La cadena de migraciones está completa: `000000000000` → `508bfd71d702` → head.
- ⚠️ Integración JWT con módulo Identity (`get_current_user_id` hardcodeado).
- ⚠️ Arranque Docker Compose no verificado localmente.
- ✅ `alembic check` pasa sin errores — modelo `UserModel` mínimo creado en Identity y metadata combinada en `env.py`.
- ⚠️ Migración placeholder `users` y modelo `UserModel` temporal - reemplazar/coordinar con Identity (Javier Otero).

Actualizar esta memoria al integrar hitos, sin duplicar el seguimiento de tareas.
