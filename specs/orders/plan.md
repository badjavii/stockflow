# Plan de implementación: Orders

Estado: Propuesta  
Referencia: `specs/orders/spec.md` (aprobado)  
Responsable: Marco Girotto  

## 1. Organización del módulo

Estructura de paquetes en `src/orders/` respetando la arquitectura hexagonal del proyecto (monolito modular):

```
src/orders/
├── __init__.py
├── domain/
│   ├── __init__.py
│   ├── entities.py         # Order, OrderItem, OrderStatus
│   ├── exceptions.py       # EmptyOrderError, AlreadyConfirmedOrderError, etc.
│   └── value_objects.py    # Money / Decimal helpers si se requieren
├── application/
│   ├── __init__.py
│   ├── use_cases.py        # CalculateOrderTotalUseCase, ConfirmOrderUseCase
│   ├── dtos.py             # OrderDTO, OrderItemDTO, ConfirmOrderResponseDTO
│   └── ports/
│       ├── __init__.py
│       ├── order_repository.py  # Puerto de persistencia de pedidos
│       └── inventory_port.py    # Puerto de comunicación abstracta con Inventory
└── adapters/
    ├── __init__.py
    ├── input/
    │   ├── __init__.py
    │   └── http/
    │       ├── __init__.py
    │       ├── router.py        # FastAPI Router (/orders/{id}/confirm, etc.)
    │       └── schemas.py       # Schemas Pydantic de entrada/salida HTTP
    └── output/
        ├── __init__.py
        ├── persistence/
        │   ├── __init__.py
        │   ├── models.py        # Modelos SQLAlchemy (OrderModel, OrderItemModel)
        │   └── repository.py    # PostgresOrderRepository (implementa OrderRepository)
        └── inventory/
            ├── __init__.py
            └── adapter.py       # InventoryAdapter (implementa InventoryPort)
```

---

## 2. Responsabilidades y contratos

### 2.1 Componentes de Dominio
- **`Order` (Agregado Raíz)**:
  - Campos: `id: UUID`, `customer_id: UUID`, `status: OrderStatus`, `items: List[OrderItem]`, `created_at`, `updated_at`.
  - Métodos:
    - `calculate_subtotal() -> Decimal`: suma los subtotales de sus `OrderItem`.
    - `calculate_tax() -> Decimal`: suma los impuestos snapshot de sus `OrderItem`.
    - `calculate_total() -> Decimal`: retorna `subtotal + tax`.
    - `confirm() -> None`: valida que no esté vacío (`RN-02`) y que su estado sea `DRAFT` (`RN-05`), actualizando el estado a `CONFIRMED`.
- **`OrderItem` (Entidad interna)**:
  - Campos: `id: UUID`, `product_id: UUID`, `unit_price: Decimal`, `tax_rate: Decimal`, `quantity: int`.
  - Métodos:
    - `calculate_subtotal() -> Decimal`: `unit_price * quantity`.
    - `calculate_tax() -> Decimal`: `subtotal * tax_rate`.
    - `calculate_total() -> Decimal`: `subtotal + tax`.
- **`OrderStatus` (Enum)**: `DRAFT`, `CONFIRMED`, `CANCELLED`.
- **Excepciones de dominio**:
  - `EmptyOrderError` (RN-02)
  - `AlreadyConfirmedOrderError` (RN-05)
  - `InvalidQuantityError` (RN-01)
  - `OrderNotFoundError`
  - `InsufficientStockError` (RN-03 / delegada de puerto)
  - `ProductNotFoundError` (delegada de puerto)

### 2.2 Casos de Uso (Capa de Aplicación)
- **`CalculateOrderTotalUseCase`**:
  - Entrada: `order_id: UUID`, `current_user_id: UUID`, `is_admin: bool`.
  - Flujo: Obtiene la orden del repositorio, valida propiedad/rol (`RN-07`), invoca `order.calculate_total()` y retorna DTO con desglose (subtotal, impuestos, total).
- **`ConfirmOrderUseCase`**:
  - Entrada: `order_id: UUID`, `current_user_id: UUID`.
  - Flujo:
    1. Recupera la orden de `OrderRepository` (si no existe, lanza `OrderNotFoundError`).
    2. Valida propiedad del pedido por el cliente (`RN-07`).
    3. Ejecuta validaciones de dominio previas (`order.confirm()` comprueba `RN-02` y `RN-05`).
    4. Invoca `InventoryPort.deduct_stock(items)` enviando pares `(product_id, quantity)` (`RN-03`, `RN-04`).
    5. Guarda el estado actualizado del pedido en `OrderRepository.save(order)`.
    6. Retorna DTO de respuesta con el pedido confirmado.

### 2.3 Puertos (Interfaces abstractas)
- **`OrderRepository` (Salida)**:
  - `get_by_id(order_id: UUID) -> Optional[Order]`
  - `save(order: Order) -> None`
- **`InventoryPort` (Salida)**:
  - `deduct_stock(items: List[Tuple[UUID, int]]) -> None`: Invoca el descuento de existencias de forma atómica. Si falla algún ítem, lanza `InsufficientStockError` o `ProductNotFoundError`.

### 2.4 Adaptadores
- **Entrada (HTTP / FastAPI)**:
  - Router `/orders`: endpoints `POST /orders/{id}/confirm`, `GET /orders/{id}`.
  - Convierte los DTOs de aplicación a Schemas Pydantic y mapea excepciones de dominio a códigos HTTP (`400 Bad Request`, `404 Not Found`, `409 Conflict`, `422 Unprocessable Entity`).
- **Salida (Persistencia)**:
  - `PostgresOrderRepository`: Implementación SQLAlchemy 2.0 que convierte entre `OrderModel` (base de datos) y `Order` (entidad de dominio).
- **Salida (Inventario)**:
  - `InventoryAdapter` / `DirectInventoryAdapter` / `HttpInventoryAdapter`: Dependiendo del despliegue monolítico, invoca el módulo de inventario mediante su puerto público o interfaz de servicio interna, sin acoplar el dominio de Orders a la persistencia ni a la infraestructura de Inventory.

---

## 3. Patrones y decisiones de diseño

1. **Desacoplamiento Hexagonal estricto**:
   - `Order` y `OrderItem` son clases Python puras (dataclasses/POPOs), sin dependencias de SQLAlchemy, Pydantic o FastAPI (`RNF-06`).
2. **Snapshot de precios y tributación**:
   - `unit_price` y `tax_rate` se fijan en `OrderItem` al momento del guardado inicial del ítem. El cálculo del total utiliza únicamente estos atributos.
3. **Manejo de Transacciones y Compensación (RNF-03)**:
   - Para garantizar la atomicidad todo-o-nada al confirmar, el adaptador `PostgresOrderRepository` y el adaptador de `InventoryPort` compartirán la misma sesión de base de datos SQLAlchemy o un patrón Unit of Work en la capa de persistencia real.
   - En pruebas unitarias, si `InventoryPort.deduct_stock()` falla (lanza una excepción), el caso de uso no llama a `OrderRepository.save()`, manteniendo el estado del pedido intacto en `DRAFT`.
4. **Tratamiento de Redondeo**:
   - Utilización explícita de `Decimal` con `quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)` en los métodos de dominio para evitar imprecisiones de punto flotante.

---

## 4. Estrategia de persistencia

- **Modelos SQLAlchemy**:
  - `OrderModel`: tabla `orders` (`id` PK UUID, `customer_id` UUID, `status` VARCHAR/ENUM, `created_at` TIMESTAMPTZ, `updated_at` TIMESTAMPTZ).
  - `OrderItemModel`: tabla `order_items` (`id` PK UUID, `order_id` FK UUID, `product_id` UUID, `unit_price` NUMERIC(12,2), `tax_rate` NUMERIC(5,4), `quantity` INTEGER).
- **Mapeo / Data Mapper**:
  - `PostgresOrderRepository` realiza la conversión bidireccional entre agregados de dominio `Order` y modelos ORM `OrderModel`. El dominio nunca expone modelos de ORM.

---

## 5. Estrategia de pruebas (TDD)

1. **Pruebas Unitarias de Dominio (`tests/orders/domain/`)**:
   - `test_order_total_calculation.py`: Verifica cálculo de subtotal, impuesto y total en pedidos vacíos, con un ítem, múltiples ítems y snapshots (CA-ORD-01, CA-ORD-02, CA-ORD-07).
   - `test_order_confirmation_domain.py`: Verifica las transiciones de estado de `Order` y excepciones `EmptyOrderError` (CA-ORD-03) y `AlreadyConfirmedOrderError` (CA-ORD-04).
2. **Pruebas Unitarias de Casos de Uso (`tests/orders/application/`)**:
   - `test_confirm_order_use_case.py`: Utiliza mocks/doubles de `OrderRepository` y de `InventoryPort` (`RNF-07`).
   - Escenario exitoso: Verifica llamadas a `deduct_stock` y `save` (CA-ORD-05).
   - Escenario de fallo en inventario: Verifica propasación de `InsufficientStockError` sin persistir cambios en la orden (CA-ORD-06).
3. **Pruebas de Integración / Adaptadores (`tests/orders/adapters/`)**:
   - Pruebas de repositorios con SQLite/Postgres en memoria/test container.
   - Pruebas de endpoints HTTP FastAPI utilizando `TestClient`.

---

## 6. Dependencias con otros módulos y orden de implementación

### 6.1 Dependencias
- **Identity**: Para validación de roles (`CUSTOMER` vs `ADMIN`) y autorización sobre el pedido (`customer_id == current_user_id`).
- **Inventory**: Consumido a través de `InventoryPort`. Orders no accede directamente a las tablas ni a las entidades del módulo Inventory.

### 6.2 Orden de Implementación propuesto
1. **Paso 1 (Dominio)**: Excepciones de dominio, agregados `Order`, `OrderItem`, `OrderStatus` y sus métodos de cálculo y confirmación.
2. **Paso 2 (Puertos y Casos de Uso)**: Interfaces `OrderRepository` e `InventoryPort`, DTOs y casos de uso `CalculateOrderTotalUseCase` y `ConfirmOrderUseCase`.
3. **Paso 3 (Adaptadores de Persistencia e Inventario)**: Modelos ORM, `PostgresOrderRepository` y adaptador básico de `InventoryPort`.
4. **Paso 4 (Adaptadores HTTP)**: Endpoints FastAPI (`/orders/...`), esquemas Pydantic y manejo de excepciones HTTP.
