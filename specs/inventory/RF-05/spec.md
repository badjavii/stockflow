# RF-05 · Agregar un producto a un pedido existente

Estado de propuesta · Responsable de Inventory · Gustavo Morales

## Alcance y trazabilidad

| Necesidad | Reglas | Criterios | Plan | Tareas | Pruebas |
| --- | --- | --- | --- | --- | --- |
| Incorporar productos al pedido propio | RN-01, RN-05, RN-06, RN-07 | CA-INV-01 a 04 | Pendiente | Pendientes | Pendientes |

Los identificadores CA-INV son la clave de enlace con plan, tareas y pruebas. No hay referencias asignadas en esas etapas.

### Respuesta y cálculo de importes

En caso de éxito, HTTP 200 devuelve `id` y `customer_id` (UUID), `status` (DRAFT, CONFIRMED o CANCELLED), `created_at` y `updated_at` (fecha y hora ISO 8601) e `items` (lista). Cada ítem incluye `id` y `product_id` (UUID), `quantity` (entero positivo), `unit_price` y `tax_rate` (decimales). Los identificadores y sus referencias persistentes son UUID (RT-02).

El dominio calcula el subtotal por línea multiplicando precio por cantidad y el impuesto multiplicando subtotal por tasa. Redondea ambos a dos decimales con ROUND_HALF_UP y suma los subtotales e impuestos (RN-06). El total se deriva de los ítems, sin campo propio en la respuesta ni en la persistencia.

El adaptador devuelve los errores de negocio en `detail` sin revelar credenciales ni detalles internos (RNF-09/10). Los errores de validación del esquema producen 422. Una operación rechazada conserva el pedido y los saldos.

## Incorporación de un producto

Solo el CUSTOMER propietario puede agregar productos a un pedido DRAFT. `POST /orders/{id}/items` recibe el UUID del pedido y cuatro campos obligatorios en JSON.

| Campo | Tipo | Uso |
| --- | --- | --- |
| `product_id` | UUID | Producto solicitado |
| `quantity` | Entero positivo | Cantidad adicional |
| `unit_price` | Decimal con hasta dos decimales | Precio unitario inicial |
| `tax_rate` | Decimal con hasta cinco dígitos y cuatro decimales | Tasa impositiva inicial |

1. Orders comprueba la existencia del pedido, su propiedad, la cantidad y el estado DRAFT.
2. Consulta `check_availability(product_id, quantity)` para la cantidad adicional. La consulta no reserva ni descuenta unidades.
3. En la primera incorporación guarda el precio y la tasa enviados. Si el producto ya existe, suma la cantidad a la misma línea y conserva ambos valores originales.
4. Persiste y devuelve el pedido DRAFT actualizado.

**Riesgo de integridad.** El contrato actual acepta precio y tasa del cliente sin contrastarlos con el catálogo. El solicitante puede alterar el importe inicial. Además, validar cada incremento por separado no garantiza cobertura para la cantidad acumulada.

## Criterios de aceptación

| Criterio | Resultado observable |
| --- | --- |
| CA-INV-01 · RN-01/06 | Una incorporación válida devuelve 200 con la cantidad actualizada y stock intacto. Repetir el producto conserva precio y tasa originales y el total calculado refleja la nueva cantidad. |
| CA-INV-02 · RN-01 | Una cantidad entera cero o negativa produce 400. Un campo ausente, UUID mal formado o cantidad fraccionaria produce 422. No cambia el pedido. |
| CA-INV-03 · RN-07 | Sin autenticación válida se exige 401. ADMIN y un cliente ajeno reciben 403. Un pedido inexistente produce 404. |
| CA-INV-04 · RN-05/06 | Un estado distinto de DRAFT produce 409. Producto inexistente y disponibilidad insuficiente producen 422 porque el puerto devuelve falso en ambos casos. No se modifican ítems ni importes. |

## Estado de integración

Orders ya verifica la propiedad y consulta disponibilidad en memoria. Quedan pendientes la identidad JWT real, la autorización por perfil y la consulta de existencias en PostgreSQL.
