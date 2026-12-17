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
│   ├── integration/
│   └── templates/
├── alembic/
├── alembic.ini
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
cp .env.example .env
```

Completar `.env` con las variables requeridas:

- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`: credenciales de PostgreSQL 17.
- `DATABASE_URL`: cadena PostgreSQL (ej. `postgresql+psycopg://stockflow:<password>@db:5432/stockflow` dentro de Compose).
- `JWT_SECRET_KEY`: secreto `HS256` de al menos 32 bytes (ej. `openssl rand -hex 32`).
- `JWT_ALGORITHM=HS256` y `JWT_EXPIRE_MINUTES=60`.
- `ADMIN_EMAIL` y `ADMIN_PASSWORD` (entre 15 y 128 caracteres, sin ser solo espacios).
- `API_PORT=8000`.

Nunca subir `.env` ni versionar secretos reales.

```bash
docker compose up --build -d
docker compose ps
curl http://127.0.0.1:8000/health
docker compose exec api python -m pytest tests/unit/ -v
docker compose down
```

El servicio `api` espera automáticamente a PostgreSQL 17 (`wait_for_db`), aplica las migraciones (`alembic upgrade head`), ejecuta de forma idempotente el bootstrap del usuario `ADMIN` (`app.identity.adapters.inbound.bootstrap_cli`) y arranca FastAPI/Uvicorn sin depender de montajes del código fuente del host ni servicios externos. La documentación interactiva Swagger UI queda disponible en `http://127.0.0.1:8000/docs` una vez iniciado el servicio. PostgreSQL se conserva en el volumen `postgres_data`; no ejecutar `down -v` salvo que se desee reiniciar la base de datos.

### Desarrollo y pruebas locales (Python 3.12)

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest tests/unit/ -v
```

Para ejecutar las pruebas de integración contra una instancia temporal y aislada de PostgreSQL 17 (con las bases separadas `stockflow_identity_test` marcada mediante `TEST_DATABASE_MARKER` e `inventory_test`):

```bash
TEST_DATABASE_URL="postgresql+psycopg://user:pass@127.0.0.1:5432/stockflow_identity_test" \
TEST_DATABASE_ISOLATED=1 \
TEST_DATABASE_MARKER="<marcador-unico>" \
INVENTORY_TEST_URL="postgresql+psycopg://user:pass@127.0.0.1:5432/inventory_test" \
python -m pytest -v
```

## Endpoints de la API

| Método y ruta | Perfil autorizado | Descripción |
| --- | --- | --- |
| `GET /health` | Público | Comprueba que el proceso HTTP responde (`{"status": "ok"}`). |
| `POST /auth/register` | Público | Registra un cliente (`CUSTOMER`) con correo único y contraseña de 15–128 caracteres. |
| `POST /auth/token` | Público | Autentica credenciales OAuth2 (`username` = correo) y emite JWT `HS256`. |
| `POST /products` | `ADMIN` | Crea un producto con nombre no vacío, precio decimal positivo (`Numeric(12, 2)`) y stock `>= 0`. |
| `GET /products` | `ADMIN`, `CUSTOMER` | Lista los productos del catálogo y su stock vigente. |
| `GET /products/{product_id}` | `ADMIN`, `CUSTOMER` | Consulta el detalle y stock de un producto por UUID. |
| `POST /orders` | `CUSTOMER` | Crea un pedido propio en estado `DRAFT` (`total: "0.00"`). |
| `GET /orders` | `CUSTOMER` (propios) / `ADMIN` (todos) | Lista pedidos con sus líneas y `total` calculado según `RN-06`. |
| `GET /orders/{order_id}` | `CUSTOMER` (propio) / `ADMIN` (cualquiera) | Consulta el detalle de un pedido (`403` ante pedido ajeno para `CUSTOMER`). |
| `POST /orders/{order_id}/items` | `CUSTOMER` (propio) | Agrega un producto por `product_id` y `quantity` con precio autoritativo del catálogo. |
| `POST /orders/{order_id}/confirm` | `CUSTOMER` (propio) | Confirma el pedido en `DRAFT` y descuenta el inventario de forma atómica. |

Entrega: 16 de diciembre de 2026, 11:59 p. m. Consultar [LICENSE](LICENSE).
