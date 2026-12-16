# Plan de implementación · RF-06 · Confirmar un pedido propio

Propuesta pendiente de revisión · Inventory · Gustavo Morales

Especificación de referencia [RF-06](spec.md).

## 1. Organización del módulo

Orders conserva `ConfirmOrderUseCase`, el estado y los importes del pedido. Inventory concentra las reglas de suficiencia y descuento. Sus adaptadores gestionan productos en PostgreSQL. La infraestructura delimita una transacción por confirmación y entrega la misma sesión a ambos adaptadores de persistencia.

## 2. Responsabilidades y contratos

`POST /orders/{id}/confirm` recibe el UUID del pedido sin cuerpo. Solo el CUSTOMER propietario puede confirmar. Orders entrega al puerto las cantidades persistidas, nunca valores aportados en la solicitud.

| Operación de InventoryPort | Comportamiento del adaptador |
| --- | --- |
| `check_availability` | Consultar por UUID y comparar saldo disponible con cantidad, sin mutaciones. |
| `reserve` | Proteger el saldo y registrar el par producto y cantidad una sola vez por operación. Comprobar duplicados antes de evaluar disponibilidad restante. |
| `release` | Retirar el par si existe, sin incrementar el saldo persistido ni desbloquear prematuramente la fila. |
| `deduct_stock` | Recibir una lista de pares UUID y entero, consolidar por producto y aplicar un descuento conjunto sin devolver saldos. |

Devolver 200 con el pedido CONFIRMED tras confirmar la transacción. Conservar 400 para pedido vacío, 401 para identidad inválida, 403 para acceso denegado, 404 para pedido ausente, 409 para estado incompatible y 422 para esquema inválido o stock insuficiente.

## 3. Patrones y decisiones de diseño

El adaptador consumidor traduce los errores de Inventory a `InsufficientStockError` y `ProductNotFoundError` de Orders. El segundo carece de traducción HTTP en el router actual. Mantenerlo diferenciado y verificar la reversión sin asignarle un código nuevo hasta acordarlo con Orders.

Las reservas se mantienen en memoria solo durante la transacción, con una instancia por operación. Consolidar los ítems antes de reservar para que dos líneas iguales sumen sus cantidades. Consumir cada reserva una vez al descontar y descartar el registro al terminar, incluso ante excepciones. No crear tablas de reservas.

## 4. Estrategia de persistencia

1. Abrir la transacción y bloquear el pedido con `SELECT FOR UPDATE`. Cargar los ítems después de adquirir el bloqueo. Verificar propietario, contenido, cantidades positivas y estado DRAFT. Las escrituras de ítems deben respetar el mismo bloqueo.
2. Agrupar la demanda por UUID y bloquear las filas de productos en orden ascendente de UUID. Leer los saldos vigentes y validar el conjunto antes de escribir.
3. Restar la demanda una sola vez por producto. Orders cambia el estado a CONFIRMED y conserva precios y tasas. El total se calcula desde los ítems con redondeo por línea a dos decimales.
4. Los repositorios pueden ejecutar `flush`. Solo la infraestructura confirma la transacción. Revertir ante toda excepción, incluidos fallos al guardar el pedido, y liberar la sesión.

El puerto de repositorio de Orders necesita una lectura para modificación. La consulta ordinaria actual no bloquea. Los puertos de dominio y aplicación permanecen libres de SQLAlchemy, FastAPI y sesiones concretas.

## 5. Estrategia de pruebas

Ejecutar TDD por comportamiento. Usar dobles para dominio y aplicación, pruebas HTTP para el contrato y PostgreSQL real con sesiones independientes sincronizadas para las carreras. Leer el resultado desde una sesión nueva.

| Criterio | Verificación prevista |
| --- | --- |
| CA-INV-05 | Confirmación correcta, saldos exactos y total derivado con impuestos. |
| CA-INV-06 | Pedido vacío, cantidades inválidas y falta de stock no dejan cambios. Comprobar 400 y 422 según la causa documentada. |
| CA-INV-07 | Repetir la confirmación devuelve 409 sin otro descuento. |
| CA-INV-08 | Identidad, propiedad, perfil y UUID se validan antes de descontar. |
| CA-INV-13 | Líneas repetidas se suman. La demanda exacta deja cero y el exceso revierte todo. |
| CA-INV-14 | Producto ausente o fallo inducido tras el descuento revierte estado y saldos. Verificar reserva y liberación idempotentes. |
| CA-INV-15 | Dos pedidos compiten por una unidad. Obtener un 200 y un 422 con saldo final cero. |
| CA-INV-16 | Dos solicitudes sobre el mismo pedido producen un 200 y un 409. Comprobar también la carrera con una escritura de ítems. |
| CA-INV-17 | Tras reiniciar los servicios con el volumen conservado, recuperar estado, ítems, total derivado y saldos coherentes. |

## 6. Dependencias con otros módulos

Coordinar con Marco la lectura protegida, el manejo del producto ausente y la sustitución del adaptador en memoria. Coordinar con Javier la identidad autenticada y el límite transaccional común. La simulación actual de reservas no acredita descuentos persistentes ni seguridad concurrente. Exigir evidencia de reversión y concurrencia en PostgreSQL antes de activar el adaptador real.
