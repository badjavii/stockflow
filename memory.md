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
- Documentación del código Python en español siguiendo el estilo Doxygen definido en docs/conventions.md (etiquetas en encabezados, clases, funciones, constantes `## @brief` y separadores de sección), sin instalar Doxygen ni añadir encabezados a `__init__.py` vacíos.
- Entorno de ejecución local con Docker Compose y servicios api y db.

## Siguiente etapa

Cada integrante analiza los requisitos de su módulo, elabora y revisa su especificación, define el plan y las tareas, e implementa mediante TDD. Coordinar en el equipo los contratos concretos, las sesiones de persistencia y los cambios en infraestructura compartida. El avance de cada módulo se mantiene en su tasks.md.

## Última verificación

Configuración técnica integrada en el PR #2 y ramas sincronizadas. El workflow de CI de dicha integración inicializó los contenedores, pero falló en checkout antes de instalar dependencias o ejecutar las pruebas. No se considera verificado el arranque local de Docker ni la prueba de salud. Los casos de uso y las pruebas de negocio aún no se han implementado.

Actualizar esta memoria al integrar hitos, sin duplicar el seguimiento de tareas.
