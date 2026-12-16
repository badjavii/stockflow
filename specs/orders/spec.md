# Especificación: Orders

Estado: Propuesta / Borrador  
Responsable: Marco Girotto  

## 1. Objetivo y alcance

### 1.1 Objetivo
Especificar el comportamiento y los contratos del módulo `orders` para dos funcionalidades principales:
1. **Cálculo del total de un pedido (RN-06)**: Cálculo determinista del subtotal, impuestos snapshot por línea y total general de un pedido.
2. **Confirmación de un pedido (RN-02, RN-03, RN-04, RN-05)**: Validación de estado, verificación y descuento de stock atómico todo-o-nada con compensación, y cambio de estado a `CONFIRMED`.

### 1.2 Alcance
- Definición de entidades de dominio: `Order`, `OrderItem`, `OrderStatus`.
- Métodos de dominio: cálculo de subtotal, impuestos y total en `Order` y `OrderItem`; transición de estado `confirm()`.
- Servicio / Caso de Uso de Aplicación: `ConfirmOrderUseCase` y `CalculateOrderTotalUseCase` (o consulta de total).
- Definición de puertos abstractos: `OrderRepository` e `InventoryPort`.
- Definición de excepciones de dominio específicas (`EmptyOrderError`, `AlreadyConfirmedOrderError`, `InsufficientStockError`, `ProductNotFoundError`).

### 1.3 Fuera de alcance
- Controladores HTTP y rutas FastAPI.
- Persistencia ORM / PostgreSQL y migraciones Alembic.
- Gestión del catálogo de productos y actualización de existencias en catálogo (responsabilidad de `inventory`).
- Procesamiento de pagos, facturación o envíos.

---

## 2. Actores, entidades y relaciones

### 2.1 Actores
- **CUSTOMER**: Usuario que crea, modifica, consulta sus propios pedidos y solicita la confirmación de su pedido en borrador.
- **ADMIN**: Usuario administrador que puede consultar pedidos de cualquier usuario en el sistema.

### 2.2 Entidades de Dominio
- **`Order` (Agregado Raíz)**:
  - `id: UUID`: Identificador único del pedido (RT-02).
  - `customer_id: UUID`: Identificador del cliente propietario (RN-07).
  - `status: OrderStatus`: Estado actual (`DRAFT` / `CONFIRMED` / `CANCELLED`).
  - `items: List[OrderItem]`: Lista de líneas que integran el pedido.
  - `created_at: datetime`: Fecha y hora de creación del pedido.
  - `updated_at: datetime`: Fecha y hora de última modificación.

- **`OrderItem` (Entidad / Value Object del Agregado)**:
  - `id: UUID`: Identificador de la línea de pedido.
  - `product_id: UUID`: Identificador del producto (RT-02).
  - `unit_price: Decimal`: Snapshot del precio unitario en el momento de adición.
  - `tax_rate: Decimal`: Snapshot de la tasa de impuesto aplicable en el momento de adición (ej. `Decimal("0.16")`).
  - `quantity: int`: Cantidad de unidades solicitadas ($quantity > 0$, RN-01).

### 2.3 Relaciones
- `Order` contiene una colección de `OrderItem`.
- `Order` interactúa con el catálogo a través de `InventoryPort` para validar disponibilidad y solicitar el descuento de existencias al confirmar.

---

## 3. Requerimientos funcionales

| ID | Requisito | Módulo | Descripción |
| --- | --- | --- | --- |
| **RF-07** | Crear pedidos propios | Orders | Inicialización de pedido con UUID, cliente asignado, estado `DRAFT` y fecha actual. |
| **RF-08** | Agregar productos y cantidades | Orders | Incorporar líneas con snapshots de `unit_price` y `tax_rate`. |
| **RF-09** | Consultar pedidos propios y del sistema | Orders | Recuperación de datos del pedido y su total calculado. |
| **RF-10** | Confirmar pedidos propios | Orders | Transición de `DRAFT` a `CONFIRMED` previa verificación y descuento de stock atómico. |

---

## 4. Requerimientos no funcionales

| ID | Requisito | Descripción / Verificación |
| --- | --- | --- |
| **RNF-03** | Confirmación atómica | Si falla el descuento de stock de cualquier producto, la confirmación se revierte (rollback / compensación) y el pedido se mantiene en `DRAFT`. |
| **RNF-04** | Prevención de stock negativo | Garantizado mediante la ejecución atómica delegada en `InventoryPort` y bloqueo de persistencia. |
| **RNF-06** | Núcleo independiente de infraestructura | El dominio y los casos de uso no importan `fastapi`, `sqlalchemy` ni módulos de persistencia/HTTP. |
| **RNF-07** | Pruebas con dobles de puertos | El 100% de los casos de uso se comprueba mediante unit tests usando test doubles de `OrderRepository` e `InventoryPort`. |

---

## 5. Reglas de negocio

- **RN-01 (Cantidad mayor a cero)**: Toda línea del pedido (`OrderItem`) debe tener `quantity > 0`.
- **RN-02 (No confirmar pedido vacío)**: Un pedido sin elementos (`items` vacío) no puede ser confirmado. Intentarlo genera una excepción `EmptyOrderError`.
- **RN-03 (Verificación de stock previa)**: No se puede confirmar un pedido si alguno de sus productos no existe o no dispone de stock suficiente. La verificación la realiza `InventoryPort`.
- **RN-04 (Descuento de stock al confirmar)**: Al confirmar correctamente un pedido, se descuenta la cantidad de cada producto en el inventario.
- **RN-05 (Inmutabilidad de pedido confirmado)**: No se puede confirmar un pedido que ya se encuentre en estado `CONFIRMED` (o distinto de `DRAFT`). Re-confirmar genera `AlreadyConfirmedOrderError`.
- **RN-06 (Cálculo del total del pedido)**:
  - El subtotal, impuesto y total de cada ítem se calculan exclusivamente a partir de los snapshots (`unit_price` y `tax_rate`) almacenados en `OrderItem`:
    $$\text{subtotal\_item} = \text{unit\_price} \times \text{quantity}$$
    $$\text{tax\_item} = \text{subtotal\_item} \times \text{tax\_rate}$$
    $$\text{total\_item} = \text{subtotal\_item} + \text{tax\_item}$$
  - El total general del pedido es la suma de los totales de todas sus líneas:
    $$\text{total\_order} = \sum \text{total\_item}$$
  - Todos los importes financieros utilizan la clase `Decimal` y redondeo estándar a 2 decimales (`ROUND_HALF_UP`).

---

## 6. Restricciones y decisiones tomadas

1. **Snapshot de `tax_rate` en la línea de pedido**:
   - `tax_rate` se captura como snapshot en `OrderItem` al agregar el producto.
   - Durante la confirmación y el cálculo del total **no se consulta a Inventory** para obtener la tasa de impuesto ni el precio.

2. **Confirmación Todo-o-Nada con Compensación**:
   - La confirmación es atómica: si la reserva/descuento de un producto falla en `InventoryPort.deduct_stock()`, la operación completa se revierte de inmediato.
   - Si existieron reservas parciales en la llamada, el puerto las compensa/libera, asegurando que ningún producto quede descontado y el pedido permanezca en `DRAFT`.

3. **Responsabilidad de detección de stock e inexistencia**:
   - La detección de producto inexistente y de stock insuficiente es responsabilidad de `InventoryPort`.
   - `Orders` delega la operación invocando `deduct_stock` y reacciona ante las excepciones arrojadas por el puerto (`ProductNotFoundError`, `InsufficientStockError`).

---

## 7. Criterios de aceptación

- **CA-ORD-01 (RN-06 - Total de pedido vacío)**
  - **Dado** un pedido en estado `DRAFT` sin ítems.
  - **Cuando** se solicita el cálculo del total.
  - **Entonces** se obtiene subtotal = 0.00, impuesto = 0.00 y total = 0.00 (`Decimal`).

- **CA-ORD-02 (RN-06 - Total de pedido con múltiples ítems y snapshot)**
  - **Dado** un pedido con los siguientes ítems:
    - Ítem A: 2 unidades, `unit_price` = 10.00, `tax_rate` = 0.16 (subtotal = 20.00, impuesto = 3.20).
    - Ítem B: 1 unidad, `unit_price` = 15.00, `tax_rate` = 0.00 (subtotal = 15.00, impuesto = 0.00).
  - **Cuando** se calcula el total del pedido.
  - **Entonces** subtotal = 35.00, impuesto acumulado = 3.20 y total del pedido = 38.20.

- **CA-ORD-03 (RN-02 - Rechazo de confirmación en pedido vacío)**
  - **Dado** un pedido en estado `DRAFT` sin ítems.
  - **Cuando** el cliente solicita confirmar el pedido.
  - **Entonces** se lanza `EmptyOrderError`, el estado permanece en `DRAFT` y no se efectúa ninguna llamada a `InventoryPort`.

- **CA-ORD-04 (RN-05 - Rechazo de re-confirmación)**
  - **Dado** un pedido cuyo estado actual es `CONFIRMED`.
  - **Cuando** se solicita confirmar el pedido nuevamente.
  - **Entonces** se lanza `AlreadyConfirmedOrderError` y no se solicita descuento de stock a `InventoryPort`.

- **CA-ORD-05 (RN-03, RN-04 - Confirmación exitosa y descuento de stock)**
  - **Dado** un pedido en estado `DRAFT` con 2 ítems y stock suficiente en inventario.
  - **Cuando** el caso de uso `ConfirmOrderUseCase` ejecuta la confirmación.
  - **Entonces**:
    1. Se llama a `InventoryPort.deduct_stock([(prod1, qty1), (prod2, qty2)])`.
    2. El estado del pedido se actualiza a `CONFIRMED`.
    3. Se guarda el pedido actualizado mediante `OrderRepository.save()`.

- **CA-ORD-06 (RN-03, RNF-03 - Rechazo y rollback por stock insuficiente)**
  - **Dado** un pedido en estado `DRAFT` con ítems A y B, donde el ítem B carece de stock suficiente.
  - **Cuando** `ConfirmOrderUseCase` ejecuta la confirmación e `InventoryPort.deduct_stock()` lanza `InsufficientStockError`.
  - **Entonces**:
    1. La excepción `InsufficientStockError` se propaga.
    2. El estado del pedido permanece en `DRAFT`.
    3. No se guardan cambios en `OrderRepository`.

- **CA-ORD-07 (RN-06 - Independencia del snapshot frente a cambios en inventario)**
  - **Dado** un ítem de pedido grabado previamente con `unit_price` = 50.00 y `tax_rate` = 0.16.
  - **Cuando** en el módulo de inventario se modifica el precio del producto a 60.00 y su tasa a 0.18.
  - **Entonces** el cálculo del total del pedido mantiene los valores snapshot (50.00 y 0.16), obteniendo total del ítem = 58.00.

- **CA-ORD-08 (RN-01 - Rechazo de ítem con cantidad no positiva)**
  - **Dado** un intento de agregar un ítem con cantidad <= 0.
  - **Cuando** se crea o agrega el `OrderItem`.
  - **Entonces** se lanza `InvalidQuantityError` y la línea no se añade al pedido.

---

## 8. Contratos de entrada/salida esperados (Firmas de Dominio y Puertos)

```python
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import List, Optional, Tuple
from uuid import UUID

class OrderStatus(str, Enum):
    DRAFT = "DRAFT"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"

@dataclass
class OrderItemDomain:
    id: UUID
    product_id: UUID
    unit_price: Decimal
    tax_rate: Decimal
    quantity: int

    def calculate_subtotal(self) -> Decimal:
        """Subtotal de la línea: unit_price * quantity"""
        ...

    def calculate_tax(self) -> Decimal:
        """Impuesto de la línea: calculate_subtotal() * tax_rate"""
        ...

    def calculate_total(self) -> Decimal:
        """Total de la línea: subtotal + tax"""
        ...

@dataclass
class OrderDomain:
    id: UUID
    customer_id: UUID
    status: OrderStatus
    items: List[OrderItemDomain]
    created_at: datetime
    updated_at: datetime

    def calculate_subtotal(self) -> Decimal: ...
    def calculate_tax(self) -> Decimal: ...
    def calculate_total(self) -> Decimal: ...
    def confirm(self) -> None: ...

class InventoryPort(ABC):
    @abstractmethod
    def deduct_stock(self, items: List[Tuple[UUID, int]]) -> None:
        """
        Solicita el descuento de stock de los productos indicados.
        Operación atómica todo-o-nada.
        Lanza InsufficientStockError o ProductNotFoundError si falla.
        """
        ...

class OrderRepository(ABC):
    @abstractmethod
    def get_by_id(self, order_id: UUID) -> Optional[OrderDomain]: ...

    @abstractmethod
    def save(self, order: OrderDomain) -> None: ...
```

---

## 9. Supuestos y decisiones pendientes

1. **Estrategia de Redondeo Financiero**:
   - *Supuesto*: Se utiliza `ROUND_HALF_UP` a 2 decimales para importes intermedios y finales (`Decimal.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)`).
   - *Pendiente de revisión*: Confirmar si la coordinación técnica del proyecto mantiene esta política común para todos los módulos.
2. **Jerarquía de Excepciones del Puerto**:
   - *Supuesto*: `InventoryPort` expone o relanza excepciones acordadas a nivel de contrato de módulo (`InsufficientStockError`, `ProductNotFoundError`).
   - *Pendiente de revisión*: Validar si las excepciones se definen en un paquete común de dominio/puertos o se capturan en el adaptador de Orders.
3. **Manejo Transaccional en Adaptadores de Persistencia**:
   - *Supuesto*: La actualización del pedido en `OrderRepository.save()` y la llamada a `InventoryPort.deduct_stock()` ocurrirán en una misma transacción de base de datos cuando se ejecute con el adaptador real de PostgreSQL.
