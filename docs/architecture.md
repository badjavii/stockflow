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

## Contratos generales aprobados

- Identidad autenticada: UUID, perfil y forma de suministrarla a los casos de uso; validación y errores.
- Inventario: lectura de precio, disponibilidad y descuento transaccional; evitar acceso directo de Orders a tablas de Inventory.
- Transacción de confirmación: un mismo límite transaccional para estado y descuento; estrategia de bloqueo/actualización condicional y rollback. Unit of Work es candidato, no requisito impuesto.
- Tipos comunes: UUID, Decimal para importes, estado de pedido, tiempo y errores. Acordar política de precio histórico e ítems repetidos.
- Configuración común: Python 3.12, SQLAlchemy 2, psycopg 3, Alembic, PostgreSQL 17 y Pytest. Queda acordar las sesiones, migraciones concretas, bootstrap ADMIN, registro de routers y fixtures de PostgreSQL.

Javier coordina los cambios comunes. Estos contratos generales constituyen la base aprobada por Javier; los responsables concretarán las firmas y decisiones de implementación en sus planes antes de implementar dependencias entre módulos. Las dependencias de arranque se fijan en requirements.txt por rangos compatibles; no se ha aprobado aún el modelo físico ni las firmas de los puertos.
 
## Infraestructura inicial

FastAPI se ejecuta con Uvicorn; Pydantic Settings es la biblioteca prevista para configuración, PyJWT y pwdlib/Argon2 para autenticación. La configuración usa variables de entorno, no secretos versionados. Docker Compose levanta PostgreSQL y el proceso HTTP; PostgreSQL tiene volumen persistente. GET /health verifica exclusivamente que la API responde, no la conexión a la base de datos ni los casos de uso. La implementación de sesiones, migraciones y autenticación se hará después de los documentos SDD correspondientes.
