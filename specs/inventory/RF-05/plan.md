# Plan de implementación · RF-05 · Agregar un producto a un pedido existente

Propuesta pendiente de revisión · Inventory · Gustavo Morales

Especificación de referencia [RF-05](spec.md).

## 1. Organización del módulo

Orders conserva la ruta, el caso de uso `AddItemToOrderUseCase` y el agregado de pedido. Inventory aporta la consulta de disponibilidad real. El dominio de Inventory compara cantidades y la aplicación obtiene el saldo mediante un puerto de lectura. El adaptador PostgreSQL reside en Inventory.

El adaptador de integración que implementa `InventoryPort` pertenece al lado consumidor de Orders. La composición de la aplicación le inyectará el servicio de Inventory sin introducir dependencias entre los dominios.

## 2. Responsabilidades y contratos

`POST /orders/{id}/items` recibe `product_id` UUID, `quantity` entera positiva, `unit_price` Decimal de dos decimales y `tax_rate` Decimal de hasta cuatro decimales. El actor procede de Identity.

1. Orders comprueba el perfil CUSTOMER, la propiedad, la cantidad y el estado DRAFT.
2. El adaptador delega `check_availability(product_id, quantity)` al servicio de lectura. Devuelve falso si el producto falta o el saldo es inferior al incremento solicitado. Un error de conexión se propaga como fallo técnico.
3. Orders conserva el precio y la tasa de la primera línea al acumular cantidades. Guarda el pedido y devuelve 200 con `OrderResponse`. El total permanece calculado en el dominio.

Se conservan los errores de negocio en `detail`. Una cantidad no positiva produce 400, identidad ausente o inválida 401, falta de permiso 403, pedido ausente 404, estado incompatible 409 y esquema inválido o disponibilidad insuficiente 422.

## 3. Patrones y decisiones de diseño

Usar un puerto de lectura que devuelva saldo entero o ausencia por UUID. Distinguir el saldo cero del producto inexistente antes de traducir ambos al resultado booleano. Mantener la regla de suficiencia en Inventory y la acumulación de ítems en Orders.

La operación no reserva ni descuenta. Validar únicamente el incremento permite que la suma de varias incorporaciones supere el saldo. El precio y la tasa enviados por el cliente también pueden alterar el importe. Se documentan ambas limitaciones para conservar el contrato acordado.

## 4. Estrategia de persistencia

Consultar únicamente el saldo de `products` por clave primaria, sin bloqueo exclusivo sobre el producto. No se requiere una migración propia para esta lectura.

Para evitar escrituras sobre un pedido que acaba de confirmarse, coordinar en Orders una lectura para modificación que bloquee la fila del pedido antes de cargar sus ítems. Mantener el bloqueo hasta guardar o revertir. La sesión será local a la operación. Un rechazo no debe dejar cambios persistidos.

## 5. Estrategia de pruebas

Aplicar TDD con dobles de puertos, integración PostgreSQL y regresión HTTP de Orders. Registrar RED y GREEN por comportamiento.

| Criterio | Verificación prevista |
| --- | --- |
| CA-INV-01 | Saldo exacto y superior, acumulación con precio y tasa originales, respuesta 200 y saldo intacto. |
| CA-INV-02 | Cero y negativos devuelven 400. Ausencias de campos, fracciones y UUID inválidos devuelven 422. No se guarda el pedido. |
| CA-INV-03 | Verificar 401, 403 y 404 sin consultar stock ni modificar ítems ante rechazo previo. |
| CA-INV-04 | Producto ausente o saldo insuficiente devuelven 422. Un pedido fuera de DRAFT devuelve 409 incluso tras una modificación concurrente. |

## 6. Dependencias con otros módulos

Inventory requiere el catálogo persistente. Coordinar con Marco el adaptador, la lectura protegida y la regresión de Orders. Con Javier, acordar la identidad verificada, la sesión por operación y el registro del router. Mantener el doble en memoria para pruebas. Activar el adaptador real en producción solo cuando cubra todos los métodos del puerto, sin mezclar saldos reales y simulados.
