# Tareas · RF-06 · Confirmar un pedido propio

Propuesta pendiente de revisión · Inventory · Gustavo Morales

[Especificación](spec.md) · [Plan](plan.md)

Tercer bloque. Requiere el catálogo y la consulta de disponibilidad. Las rutas internas parten de `app/inventory/`. Las que empiezan por `app/`, `tests/` o `alembic/` parten de la raíz. Coordinar cambios externos antes de ejecutarlos. Aplicar las convenciones Doxygen del proyecto al código Python.

## T-INV-05. Demanda consolidada

- [x] Completada

**Capa:** Dominio

**Objetivo:** Agrupar cantidades positivas por UUID y validar toda la demanda antes de descontar.

**Requisitos y criterios asociados:** RF-06 · CA-INV-05, CA-INV-06, CA-INV-13

**Archivos previstos:** `domain/stock.py`, `domain/exceptions.py`

**Dependencias y restricciones:** Reutilizar la regla de suficiencia. Orders rechaza el pedido vacío.

**Pruebas previstas:** Combinar líneas idénticas, demanda exacta, cantidades no positivas y exceso en el último producto.

**Resultado esperado:** Cada producto tiene una demanda única y ninguna cantidad inválida queda oculta por la suma.

**Criterio de verificación:** Comparar totales por UUID y comprobar que un rechazo conserva todos los saldos.

**Evidencia TDD:** RED con seis fallos de consolidación y validación. GREEN con 17 pruebas de unittest en tests/unit/inventory. Regresión en Docker con PostgreSQL 17 y Python 3.12, `python -m pytest -q -p no:cacheprovider --tb=short --disable-warnings` con 101 pruebas y 19 subpruebas aprobadas, 19 advertencias.

## T-INV-06. Reservas y descuento conjunto

- [x] Completada

**Capa:** Aplicación

**Objetivo:** Implementar reserve, release y deduct_stock con reservas acotadas a la operación y errores diferenciados.

**Requisitos y criterios asociados:** RF-06 · CA-INV-05, CA-INV-13, CA-INV-14

**Archivos previstos:** `application/stock.py`, `application/ports/stock.py`

**Dependencias y restricciones:** T-INV-05. Consolidar antes de reservar. Evitar estado global y confirmaciones independientes.

**Pruebas previstas:** Repetir reserva y liberación del mismo par, simular producto ausente y fallo al descontar. Abrir una segunda operación.

**Resultado esperado:** Cada reserva se consume como máximo una vez y ninguna sobrevive al cierre.

**Criterio de verificación:** Verificar con dobles que liberar no incrementa el saldo persistido y que ausencia e insuficiencia se distinguen.

**Evidencia TDD:** RED por módulo ausente y doble conteo de reservas parciales. GREEN con cinco pruebas de reservas usando dobles. La persistencia transaccional queda pendiente. Regresión Docker con `python -m pytest -q -p no:cacheprovider --tb=short --disable-warnings`, 108 pruebas y 19 subpruebas aprobadas, 19 advertencias.

## T-INV-07. Bloqueo y persistencia de saldos

- [x] Completada

**Capa:** Persistencia

**Objetivo:** Leer productos con SELECT FOR UPDATE en orden ascendente de UUID y descontar con la sesión compartida.

**Requisitos y criterios asociados:** RF-06 · CA-INV-14, CA-INV-15, CA-INV-16

**Archivos previstos:** `adapters/outbound/persistence/stock.py`

**Dependencias y restricciones:** T-INV-06. Acordar con Javier el límite transaccional y con Marco el bloqueo previo del pedido.

**Pruebas previstas:** Usar sesiones PostgreSQL independientes, demandas en orden inverso y fallo posterior al primer descuento.

**Resultado esperado:** Los cambios se hacen visibles juntos y ningún saldo queda negativo.

**Criterio de verificación:** Leer desde una sesión nueva tras commit y rollback. Verificar que el repositorio nunca confirma por separado.

**Evidencia TDD:** RED por escritor ausente. GREEN en test_stock_writer.py con reversión, aislamiento y demandas inversas en dos sesiones PostgreSQL 17. Regresión Docker con `python -m pytest -q -p no:cacheprovider --tb=short --disable-warnings`, 112 pruebas y 19 subpruebas aprobadas, 32 advertencias.

## T-INV-08. Confirmación integrada

- [x] Completada

**Capa:** Aplicación y adaptadores de Orders

**Objetivo:** Integrar el puerto completo con ConfirmOrderUseCase y POST /orders/{id}/confirm. Bloquear el pedido antes de cargar sus ítems.

**Requisitos y criterios asociados:** RF-06 · CA-INV-05, CA-INV-06, CA-INV-07, CA-INV-08, CA-INV-14

**Archivos previstos:** `app/orders/application/ports/order_repository.py`, `app/orders/adapters/outbound/persistence/repository.py`, `app/orders/adapters/outbound/inventory/adapter.py`

**Dependencias y restricciones:** T-INV-07. Coordinar con Marco la traducción HTTP de ProductNotFoundError y con Javier la identidad y transacción común.

**Pruebas previstas:** Cubrir pedido válido, vacío, repetido, ajeno, ADMIN, JWT inválido, UUID inválido, pedido ausente, falta de saldo y fallo al guardar.

**Resultado esperado:** Solo tras el commit se devuelve 200 con CONFIRMED. El total se deriva de precios e impuestos originales.

**Criterio de verificación:** Verificar 400, 409, 403, 401, 422 y 404 según la causa. Ante producto ausente verificar HTTP 422 y reversión completa.

**Evidencia TDD:** RED con cinco fallos en test_confirmation.py al faltar la ruta registrada. GREEN y regresión en PostgreSQL 17 con `python -m pytest -q -p no:cacheprovider --tb=short --disable-warnings`, 117 pruebas y 19 subpruebas aprobadas, 48 advertencias. Se verificaron 422 por producto ausente, 409 por repetición y reversión ante fallo diferido al confirmar la transacción. JWT firmados en pruebas.

## T-INV-09. Concurrencia y recuperación

- [x] Completada

**Capa:** Integración y regresión

**Objetivo:** Acreditar atomicidad, confirmación única y persistencia en PostgreSQL real.

**Requisitos y criterios asociados:** RF-06 · CA-INV-13, CA-INV-14, CA-INV-15, CA-INV-16, CA-INV-17

**Archivos previstos:** `tests/integration/inventory/test_confirmation.py`, `tests/integration/inventory/test_concurrency.py`

**Dependencias y restricciones:** T-INV-08. Sincronizar sesiones independientes y conservar el volumen durante el reinicio.

**Pruebas previstas:** Probar líneas repetidas, fallo tras descuento, dos pedidos por una unidad, doble confirmación y alta de ítem simultánea.

**Resultado esperado:** La competencia por stock da 200 y 422. La doble confirmación da 200 y 409. El ítem concurrente queda incluido o se rechaza.

**Criterio de verificación:** Releer tras reiniciar y comparar estado, ítems, total derivado y saldos. Ejecutar regresión de Orders e Inventory antes de activar el adaptador.

**Evidencia TDD:** Pruebas de regresión sin cambios funcionales, aprobadas en la primera ejecución. En Docker con PostgreSQL 17, `python -m pytest -q -p no:cacheprovider --tb=short --disable-warnings` aprobó 122 pruebas y 19 subpruebas con 65 advertencias. test_concurrency.py sincronizó dos sesiones en cada carrera y test_confirmation.py verificó líneas repetidas y reversión. Comprobación local adicional con reinicio real y volumen conservado: mismo pedido CONFIRMED, dos ítems, precios, impuestos, total 11.00 y saldos 0 y 3.
