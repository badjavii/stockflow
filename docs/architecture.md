# Arquitectura

Monolito modular con una aplicación FastAPI y una base PostgreSQL. Cada módulo contiene dominio, aplicación (casos de uso y puertos) y adaptadores. La composición y configuración son comunes.

```mermaid
flowchart LR
    HTTP[FastAPI] --> APP[Casos de uso]
    APP --> DOM[Dominio]
    APP --> PORT[Puertos]
    DB[Adaptadores PostgreSQL] -. implementan .-> PORT
    DB --> PG[(PostgreSQL)]
```

## Responsabilidades

| Módulo | Alcance | Dependencias |
| --- | --- | --- |
| identity | Registro, autenticación, perfiles y ADMIN inicial | Persistencia de usuarios |
| inventory | Productos, precios, disponibilidad y stock | Identidad autorizada |
| orders | Pedidos, elementos, total, propiedad y confirmación | Contratos de identidad e inventario |
| infrastructure | Configuración, sesiones, composición y arranque | Adaptadores concretos |

## Contratos generales implementados

- **Identidad autenticada (`Identity`):** entrega `AuthenticatedUser(user_id: UUID, role: Role)` a través de `get_current_user`, `require_admin` y `require_customer`, verificando firma JWT `HS256`, expiración, existencia en `users`, estado activo (`is_active=True`) y coincidencia de rol vigente, con hash Argon2id (`pwdlib`) y sanitización global de errores (`SanitizedExceptionMiddleware`).
- **Inventario (`Inventory` ↔ `Orders`):** `Orders` consume `InventoryPort` (`get_unit_price`, `check_availability`, `deduct_stock`) adaptado por `InventoryAdapter` sobre `AvailabilityService` y `StockOperation`, sin consultar directamente la tabla `products` desde los casos de uso de `Orders`.
- **Transacción de confirmación y adición:** la infraestructura compartida (`app/infrastructure/database.py`) mantiene un único `Engine` con `hide_parameters=True` liberado en `_lifespan` y provee sesiones aisladas por solicitud (`session_scope` para escrituras y `get_db_session` para lecturas). En `POST /orders/{order_id}/confirm`, `LockedOrderRepository` y `SqlAlchemyStockWriter` bloquean el pedido y los productos ordenados por UUID ascendente dentro de una única transacción con `rollback` ante fallo.
- **Tipos, precios y migraciones:** identificadores `UUID`, importes `Decimal` (`Numeric(12, 2)`) positivos, finitos y representables (rechazando `NaN`/`Infinity` en dominio y PostgreSQL), fechas UTC conscientes de zona horaria (`timezone.utc`), cálculo `RN-06` sin impuestos adicionales conservando el precio histórico al incrementar unidades, y cadena única de migraciones Alembic (`000000000000` → `ece841d6ab2e`).

## Infraestructura y despliegue

FastAPI se ejecuta con Uvicorn; Pydantic Settings valida la configuración desde entorno (`DatabaseSettings` y `Settings`), PyJWT y `pwdlib[argon2]` resuelven autenticación y hashing sin secretos versionados. `docker-compose.yml` levanta exclusivamente PostgreSQL 17 (`db` con volumen `postgres_data`) y StockFlow (`api`), ejecutando `wait_for_db`, `alembic upgrade head`, `bootstrap_cli` idempotente y `uvicorn` sin requerir montajes de código del host ni servicios externos. `GET /health` comprueba exclusivamente la disponibilidad HTTP de la API.

Los puertos HTTP y PostgreSQL se publican únicamente en localhost (por defecto `API_PORT=8000` y `DB_PORT=5433`), para permitir Swagger UI y herramientas como DataGrip desde el host. La API mantiene su conexión interna a `db:5432`. `scripts/setup-local.sh` genera `.env` con credenciales aleatorias locales, sin sobrescribir configuraciones existentes.
