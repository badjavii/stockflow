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

```bash
git clone https://github.com/badjavii/stockflow.git
cd stockflow
git switch develop
```

La línea base contiene documentación y directorios reservados. La API, Dockerfile, docker-compose.yml, requirements.txt, autenticación, configuración efectiva y pruebas funcionales se incorporarán después de aprobar las especificaciones y contratos. No hay instrucciones de arranque verificadas todavía. .env.example contiene nombres candidatos sin secretos.

Entrega: 16 de diciembre de 2026, 11:59 p. m. Consultar [LICENSE](LICENSE).
