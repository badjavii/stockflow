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

## Instalación y uso

### 1. Instalación rápida con Docker Compose

Requisitos: Git, Docker con Compose v2, Bash y OpenSSL (en Windows, puede utilizarse WSL). No es necesario instalar Python ni PostgreSQL en el host para ejecutar la aplicación.

```bash
git clone https://github.com/badjavii/stockflow.git
cd stockflow
bash scripts/setup-local.sh
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

El script genera un archivo `.env` local con contraseñas aleatorias independientes para PostgreSQL y el administrador, y un secreto JWT de 64 caracteres hexadecimales. El archivo se crea con permisos restrictivos (600) y no se sobrescribe si ya existe. Para configuración manual, en lugar del script, se puede copiar `.env.example` a `.env` y completar los valores vacíos antes de iniciar los servicios.

El servicio `api` espera a PostgreSQL 17 (`wait_for_db`), aplica las migraciones (`alembic upgrade head`), inicializa de forma idempotente el usuario `ADMIN` y arranca FastAPI/Uvicorn. No requiere servicios externos de IA ni montajes del código fuente.

```bash
curl http://127.0.0.1:8000/health
```

Resultado esperado: `{"status":"ok"}`. Si aún está arrancando, consultar `docker compose ps` y `docker compose logs --tail 50 api`.

### 2. Configuración y credenciales

| Variable | Valor predeterminado o criterio |
| --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER` | `stockflow` |
| `POSTGRES_PASSWORD` | Contraseña aleatoria generada en `.env` |
| `DATABASE_URL` | `postgresql+psycopg://stockflow:<password>@db:5432/stockflow` |
| `JWT_SECRET_KEY` | Secreto aleatorio de al menos 32 bytes |
| `JWT_ALGORITHM`, `JWT_EXPIRE_MINUTES` | `HS256`, `60` minutos |
| `ADMIN_EMAIL` | `admin@example.com` en instalaciones nuevas mediante el script |
| `ADMIN_PASSWORD` | Contraseña generada; entre 15 y 128 caracteres |
| `API_PORT` | `8000`, puerto HTTP del host |
| `DB_PORT` | `5433`, puerto PostgreSQL del host |

Consultar los valores reales de la instalación en el archivo `.env` desde un editor local. Nunca subir ese archivo, compartir capturas de sus secretos ni reutilizar las credenciales en otros entornos. Si se utiliza una contraseña manual con caracteres reservados en la URL, codificarla apropiadamente en `DATABASE_URL`.

Conservar las credenciales originales si ya existe un volumen PostgreSQL. El bootstrap no restablece automáticamente la contraseña ni cambia el correo del administrador existente. Cambiar el puerto del host no exige cambiar `DATABASE_URL`: la API continúa usando `db:5432` dentro de Docker.

### 3. Uso de la API con Swagger UI

Abrir [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). La especificación OpenAPI también está disponible en [http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json). Ajustar la dirección si se modifica `API_PORT`.

1. Pulsar **Authorize** e introducir el valor de `ADMIN_EMAIL` como username y `ADMIN_PASSWORD` como password. Dejar client_id y client_secret vacíos.
2. En `POST /products`, seleccionar Try it out y ejecutar con el siguiente cuerpo; guardar el UUID devuelto.

   ```json
   {"name":"Cuaderno","description":"Producto de demostración","price":"12.50","stock":10}
   ```

3. Registrar un cliente mediante `POST /auth/register`, con un correo distinto al administrador (por ejemplo, `cliente@example.com`) y una contraseña válida de 15–128 caracteres elegida para la prueba.
4. En Authorize, cerrar la sesión administrativa y autenticar al cliente con su correo y contraseña.
5. Ejecutar `GET /products` y `POST /orders`; guardar el UUID del pedido creado en estado DRAFT.
6. Ejecutar `POST /orders/{order_id}/items` con el UUID real del producto y una cantidad. Por ejemplo, para dos unidades:

   ```json
   {"product_id":"<UUID-del-producto>","quantity":2}
   ```

   Sustituir el marcador por el UUID obtenido en el paso 2. El precio se obtiene del catálogo; el total esperado es 25.00 y el stock permanece en 10.
7. Ejecutar `POST /orders/{order_id}/confirm` y comprobar mediante `GET /products/{product_id}` que el stock ahora es 8. El pedido queda CONFIRMED y una segunda confirmación devuelve 409.
8. Consultar `GET /orders` como cliente; al volver a autenticar al administrador, la misma ruta permite consultar todos los pedidos.

### 4. Conexión a PostgreSQL desde DataGrip

El puerto de PostgreSQL se publica exclusivamente en la interfaz local (`127.0.0.1`), sin exponer la base de datos a la red externa. No hace falta un archivo Compose override.

En DataGrip, crear una fuente de datos PostgreSQL (New Data Source → PostgreSQL) con estos valores:

| Campo | Valor |
| --- | --- |
| Name | StockFlow — Local |
| Host | `127.0.0.1` |
| Port | `5433` (o el valor de `DB_PORT` en `.env`) |
| User | Valor de `POSTGRES_USER` (`stockflow`) |
| Password | Valor de `POSTGRES_PASSWORD` |
| Database | Valor de `POSTGRES_DB` (`stockflow`) |
| JDBC URL | `jdbc:postgresql://127.0.0.1:5433/stockflow` |

Descargar el driver si DataGrip lo solicita, pulsar Test Connection y seleccionar el esquema `public`. La conexión sirve para inspección de datos y estructura; realizar las operaciones de negocio mediante la API para respetar las validaciones y transacciones.

```sql
SELECT id, email, role, is_active FROM users;
SELECT * FROM products;
SELECT * FROM orders;
SELECT * FROM order_items;
SELECT * FROM alembic_version;
```

La revisión Alembic esperada es `ece841d6ab2e`. Si el puerto 5433 está ocupado, asignar otro puerto libre a `DB_PORT` y ejecutar `docker compose up -d`. Si se había creado un override local que publicaba el mismo puerto, retirar esa duplicación antes de arrancar.

### 5. Administración y pruebas

```bash
docker compose ps
docker compose logs --tail 50 api
docker compose exec api python -m pytest tests/unit/ -v
docker compose down
```

Los datos persisten en el volumen `postgres_data`. `docker compose up -d` vuelve a iniciar los servicios; `docker compose down` conserva los datos. No ejecutar `docker compose down -v` salvo que se quiera eliminar deliberadamente la base de datos.

### Desarrollo y pruebas locales (Python 3.12)

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest tests/unit/ -v
```

Para ejecutar las pruebas de integración, aprovisionar una instancia temporal y aislada de PostgreSQL 17, distinta de la base de uso normal, con las bases `stockflow_identity_test` e `inventory_test`. En esa instancia de pruebas, asignar un marcador único a la primera base (sustituir `<marcador-unico>` por el mismo valor que se utilizará en la variable `TEST_DATABASE_MARKER`):

```sql
COMMENT ON DATABASE stockflow_identity_test IS 'stockflow-ephemeral-test:<marcador-unico>';
```

Las pruebas modifican datos de sus bases aisladas. No utilizar una base de producción ni la de demostración. Ejecutar con las URLs correspondientes al servidor temporal:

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
