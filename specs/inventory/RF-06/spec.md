# RF-06 · Confirmar un pedido propio

Estado de propuesta · Responsable de Inventory · Gustavo Morales

## Alcance y trazabilidad

| Necesidad | Reglas | Criterios | Plan | Tareas | Pruebas |
| --- | --- | --- | --- | --- | --- |
| Confirmar una compra una sola vez | RN-01 a RN-07 | CA-INV-05 a 08 | Pendiente | Pendientes | Pendientes |
| Evitar sobreventa y descuentos parciales | RN-01 a RN-06 | CA-INV-13 a 17 | Pendiente | Pendientes | Pendientes |

Los identificadores CA-INV son la clave de enlace con plan, tareas y pruebas. No hay referencias asignadas en esas etapas.

### Respuesta y cálculo de importes

En caso de éxito, HTTP 200 devuelve `id` y `customer_id` (UUID), `status` (DRAFT, CONFIRMED o CANCELLED), `created_at` y `updated_at` (fecha y hora ISO 8601) e `items` (lista). Cada ítem incluye `id` y `product_id` (UUID), `quantity` (entero positivo), `unit_price` y `tax_rate` (decimales). Los identificadores y sus referencias persistentes son UUID (RT-02).

El dominio calcula el subtotal por línea multiplicando precio por cantidad y el impuesto multiplicando subtotal por tasa. Redondea ambos a dos decimales con ROUND_HALF_UP y suma los subtotales e impuestos (RN-06). El total se deriva de los ítems, sin campo propio en la respuesta ni en la persistencia.

El adaptador devuelve los errores de negocio en `detail` sin revelar credenciales ni detalles internos (RNF-09/10). Los errores de validación del esquema producen 422. Una operación rechazada conserva el pedido y los saldos.

## Confirmación del pedido

Solo el CUSTOMER propietario puede confirmar. `POST /orders/{id}/confirm` recibe el UUID del pedido sin cuerpo. Las cantidades, precios y tasas proceden de los ítems persistidos.

1. Orders verifica identidad y propiedad, exige al menos un ítem con cantidades positivas y comprueba que el estado sea DRAFT.
2. Inventory agrupa la demanda por UUID de producto y comprueba que cada saldo cubra su demanda completa.
3. Se descuentan las cantidades y se realiza la transición DRAFT → CONFIRMED en una única transacción. Los importes se derivan de los valores originales de cada línea.
4. Solo después de completar la transacción se devuelve el pedido confirmado.

## Criterios de aceptación

| Criterio | Resultado observable |
| --- | --- |
| CA-INV-05 · RN-03/04/06 | Tras el 200, el pedido está CONFIRMED, los saldos reflejan exactamente la demanda agregada y el total puede reconstruirse con los precios y tasas originales. |
| CA-INV-06 · RN-01/02/03 | Pedido vacío produce 400 y stock insuficiente produce 422. Las cantidades no positivas son inválidas en el dominio. Ningún rechazo cambia saldos ni estado. |
| CA-INV-07 · RN-05 | Una segunda confirmación produce 409 sin repetir descuentos ni modificar los ítems. |
| CA-INV-08 · RN-07 | Sin autenticación válida se exige 401. ADMIN y un cliente ajeno reciben 403 antes del descuento. Un pedido inexistente produce 404 y un UUID inválido produce 422. |

## Contrato de stock

El saldo disponible es un entero no negativo. La demanda por producto es la suma de sus cantidades positivas. El puerto de Orders usa UUID de producto y cantidades enteras. El identificador del pedido permanece en el caso de uso.

| Operación | Entrada | Resultado |
| --- | --- | --- |
| `check_availability` | Producto y cantidad | Booleano. Devuelve falso ante ausencia o insuficiencia, sin modificar saldos. |
| `reserve` | Producto y cantidad | Reserva transitoria e idempotente para el mismo par dentro de una operación. |
| `release` | Producto y cantidad | Libera la reserva del par sin incrementar el saldo persistido. |
| `deduct_stock` | Lista de pares de producto y cantidad | Descuenta el conjunto completo o falla sin cambios parciales. No devuelve saldos. |

Orders invoca `deduct_stock` una vez. Las reservas internas terminan con la transacción. El puerto distingue `InsufficientStockError` (HTTP 422) de `ProductNotFoundError`. El adaptador HTTP actual carece de traducción específica para un producto ausente durante la confirmación. En ambos casos se exige revertir la operación.

### Atomicidad y concurrencia

La transacción PostgreSQL protege el pedido frente a cambios concurrentes y bloquea los productos en orden de UUID antes de validar los saldos. Orders e Inventory comparten la transacción sin confirmaciones independientes. Los puertos del núcleo no exponen sesiones, ORM ni HTTP.

| Criterio | Resultado observable |
| --- | --- |
| CA-INV-13 · RN-01/03 | La demanda acumulada igual al saldo deja cero. Si excede el saldo, se rechaza todo el conjunto con 422. |
| CA-INV-14 · RN-03/04, RNF-03 | Si falta un producto o falla una escritura, se revierten todos los descuentos y se conservan estado e ítems originales. No quedan reservas activas. |
| CA-INV-15 · RN-03/04, RNF-04 | Si dos pedidos válidos compiten por la última unidad, uno se confirma y el otro recibe 422. El saldo final es cero. |
| CA-INV-16 · RN-05, RNF-04 | Dos confirmaciones simultáneas del mismo pedido válido producen un 200, un 409 y un único descuento. |
| CA-INV-17 · RN-04/06, RNF-05 | Tras reiniciar los servicios se conservan estado, ítems y saldos. El total calculado coincide con el anterior al reinicio. |

## Estado de integración

Orders verifica la propiedad y usa un adaptador en memoria que simula el descuento mediante reservas. La autorización JWT por perfil, el descuento persistente, la transacción compartida y las garantías concurrentes en PostgreSQL siguen pendientes de implementación y verificación.
