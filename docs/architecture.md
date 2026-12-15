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

## Contratos por acordar antes de trabajar en paralelo

- Identidad autenticada: UUID, perfil y forma de suministrarla a los casos de uso; validación y errores.
- Inventario: lectura de precio, disponibilidad y descuento transaccional; evitar acceso directo de Orders a tablas de Inventory.
- Transacción de confirmación: un mismo límite transaccional para estado y descuento; estrategia de bloqueo/actualización condicional y rollback. Unit of Work es candidato, no requisito impuesto.
- Tipos comunes: UUID, Decimal para importes, estado de pedido, tiempo y errores. Acordar política de precio histórico e ítems repetidos.
- Configuración: versión Python, dependencias, ORM/driver, migraciones, sesiones, bootstrap, registro de routers y pruebas con PostgreSQL aislado.

Javier coordina cambios comunes. Los responsables deben acordar los contratos antes de implementar dependencias entre módulos. No se han aprobado firmas, versiones de bibliotecas ni modelo físico.
