<div align="center">

<!-- Title -->
<p align="center">
    <img src="assets/stockflow-logo.svg" alt="StockFlow" />
</p>

<!-- Subtitle -->
_API de gestión de pedidos y stock_

<!-- Badges -->
[![Python](https://img.shields.io/badge/Lenguaje-Python-3776AB?labelColor=181825&style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?labelColor=181825&style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/Persistencia-PostgreSQL-4169E1?labelColor=181825&style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Entorno-Docker-2496ED?labelColor=181825&style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
![SDD y TDD](https://img.shields.io/badge/Desarrollo-SDD%20%2B%20TDD-a6e3a1?labelColor=181825&style=for-the-badge)

</div>

## Sobre el proyecto

StockFlow es el proyecto final de Desarrollo de APIs con Python (UCAB). La API permite gestionar usuarios, productos, pedidos y existencias. Los clientes crean y confirman sus pedidos; los administradores gestionan el catálogo y consultan los pedidos del sistema.

La aplicación se organiza como un monolito modular con arquitectura hexagonal. FastAPI y PostgreSQL se mantienen fuera del núcleo de negocio. Se utiliza OAuth2 con JWT y Docker Compose para la ejecución local.

## Integrantes y módulos

| Integrante | GitHub | Módulo |
| --- | --- | --- |
| Javier Otero | [badjavii](https://github.com/badjavii) | Identity & Access; coordinación técnica |
| Gustavo Morales | [gusmocex4](https://github.com/gusmocex4) | Inventory |
| Marco Girotto | [Marco098765](https://github.com/Marco098765) | Orders |

Cada responsable desarrolla la funcionalidad a través de sus componentes, redacta sus especificaciones y verifica sus pruebas. La integración y la defensa son responsabilidad del equipo.

## Organización

```text
stockflow/
├── app/
│   ├── identity/
│   ├── inventory/
│   ├── orders/
│   └── infrastructure/
├── tests/
│   ├── unit/
│   └── integration/
├── specs/
│   ├── constitution.md
│   ├── requirements.md
│   ├── identity/
│   ├── inventory/
│   ├── orders/
│   └── templates/
├── docs/
│   ├── architecture.md
│   ├── conventions.md
│   ├── git-workflow.md
│   ├── agent-workflow.md
│   ├── PROMPTS.md
│   └── prompts/
├── scripts/
├── assets/
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
├── AGENTS.md
└── memory.md
```

## Desarrollo

- [Flujo Git](docs/git-workflow.md): una rama por integrante y PR hacia develop.
- [Constitución](specs/constitution.md) y [requisitos](specs/requirements.md): alcance, reglas y restricciones.
- [Arquitectura y contratos](docs/architecture.md), [convenciones](docs/conventions.md).
- [Trabajo asistido por IA](docs/agent-workflow.md), [registro de prompts](docs/PROMPTS.md).
- [Estado del proyecto](memory.md).

## Instalación y ejecución

Requisitos: Python 3.12 para desarrollo local, Docker y Docker Compose.

```bash
git clone https://github.com/badjavii/stockflow.git
cd stockflow
git switch develop
cp .env.example .env
```

Completar .env con una contraseña de PostgreSQL, el DATABASE_URL correspondiente (host db dentro de Compose), JWT_SECRET_KEY, ADMIN_EMAIL y ADMIN_PASSWORD. Usar contraseñas únicas; generar secretos localmente, por ejemplo con openssl rand -hex 32. Si la contraseña contiene caracteres reservados, codificarla en DATABASE_URL. No subir .env.

```bash
docker compose up --build -d
docker compose ps
curl http://127.0.0.1:8000/health
docker compose exec api python -m pytest -v
docker compose down
```

La documentación OpenAPI estará en http://127.0.0.1:8000/docs una vez iniciado el servicio. PostgreSQL se conserva en un volumen nombrado; no ejecutar down -v salvo que se quiera eliminar sus datos. El endpoint /health solo comprueba la respuesta HTTP.

Para desarrollar fuera de Docker:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -v
python -m uvicorn app.main:app --reload
```

La configuración inicial incluye dependencias, contenedores, paquetes y una prueba de arranque. Los casos de uso, sesiones, migraciones, OAuth2/JWT, perfiles y ADMIN inicial se incorporarán por módulo. Los comandos de Docker y pruebas requieren verificación en un entorno real; no se afirma que hayan sido ejecutados durante la inicialización.

Entrega: 16 de diciembre de 2026, 11:59 p. m. Consultar [LICENSE](LICENSE).
