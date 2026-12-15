# Registro de prompts: project

Configuración inicial del repositorio y acuerdos transversales aprobados por Javier.

## PRJ-001. Configuración de la base técnica del proyecto

- **Fecha:** no registrada con precisión
- **Agente:** ChatGPT
- **Etapa:** configuración inicial

### Prompt

*Redacción normalizada de la solicitud original.*

Refinar la línea base del repositorio para disponer de un entorno de desarrollo común. Actualizar la identificación de los integrantes en develop y establecer en AGENTS.md un registro de interacciones por módulo, con prompts y respuestas breves, legibles y sin bloques de código.

Incorporar las dependencias iniciales de Python, el Dockerfile y la configuración de Docker Compose. Sustituir los archivos .gitkeep por paquetes Python con `__init__.py` y ampliar .gitignore para excluir cachés, entornos virtuales y archivos locales. Integrar los cambios en develop y sincronizar las ramas activas.

### Respuesta

Se consolidó la identificación del equipo y la asignación de responsabilidades en el README, la memoria, el flujo Git y las especificaciones de cada módulo.

La configuración técnica adoptó Python 3.12, FastAPI, SQLAlchemy, Psycopg y PostgreSQL 17, con dependencias para autenticación, migraciones y pruebas. Se incorporaron requirements.txt, Dockerfile, docker-compose.yml, .env.example y .dockerignore. Compose define los servicios API y PostgreSQL, con comprobaciones de salud y un volumen persistente para los datos.

Se sustituyeron los 18 archivos .gitkeep por una estructura de 26 paquetes Python con `__init__.py`, se ampliaron las exclusiones de Git y se incorporó un punto de entrada HTTP mínimo con una prueba para GET /health. El registro de interacciones quedó definido en AGENTS.md y organizado por módulo, sin código fuente y con revisión humana antes del commit.

Los cambios de infraestructura se integraron mediante el [PR #2](https://github.com/badjavii/stockflow/pull/2). Las tres ramas activas se sincronizaron con develop sin modificar main ni sobrescribir trabajo de los integrantes.

### Observaciones

La base común, la metodología y los contratos generales quedaron aprobados por Javier. La ejecución de CI del commit de integración [falló en checkout](https://github.com/badjavii/stockflow/actions/runs/49451282315); la instalación de dependencias y las pruebas no llegaron a ejecutarse. La verificación local de Docker y el desarrollo de los casos de uso forman parte de la siguiente etapa.
