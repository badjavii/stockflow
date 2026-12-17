# Tareas · RF-05 · Agregar un producto a un pedido existente

Propuesta pendiente de revisión · Inventory · Gustavo Morales

[Especificación](spec.md) · [Plan](plan.md)

Segundo bloque. Requiere el catálogo persistente. Las rutas internas parten de `app/inventory/`. Las que empiezan por `app/`, `tests/` o `alembic/` parten de la raíz. Coordinar cambios externos antes de ejecutarlos. Aplicar las convenciones Doxygen del proyecto al código Python.

## T-INV-01. Disponibilidad de un producto

- [x] Completada

**Capa:** Dominio

**Objetivo:** Comparar el saldo de un producto existente con el incremento positivo solicitado.

**Requisitos y criterios asociados:** RF-05 · CA-INV-01, CA-INV-04

**Archivos previstos:** `domain/stock.py`

**Dependencias y restricciones:** Reutilizar la entidad del catálogo sin depender de HTTP ni del ORM.

**Pruebas previstas:** Comparar saldos cero, inferior, igual y superior a la demanda.

**Resultado esperado:** La igualdad permite la incorporación.

**Criterio de verificación:** Comprobar el booleano y que el saldo original permanezca intacto.

**Evidencia TDD:** `python -m unittest discover -s tests/unit/inventory`. RED con cuatro incrementos inválidos aceptados. GREEN con 11 pruebas aprobadas. Regresión con `-v` tras centralizar permisos de lectura, 11 aprobadas. Sin HTTP ni base de datos.

## T-INV-02. Consulta de disponibilidad

- [x] Completada

**Capa:** Aplicación

**Objetivo:** Definir un puerto de lectura de saldo por UUID y el servicio que aplica la regla de suficiencia.

**Requisitos y criterios asociados:** RF-05 · CA-INV-01, CA-INV-02, CA-INV-04

**Archivos previstos:** `application/ports/stock.py`, `application/availability.py`

**Dependencias y restricciones:** T-INV-01. Orders valida la cantidad antes de consultar.

**Pruebas previstas:** Usar un doble con producto ausente, saldo cero, saldo suficiente y error de conexión. Verificar que cantidades inválidas no llegan al puerto desde Orders.

**Resultado esperado:** La ausencia y la insuficiencia devuelven falso. Los errores técnicos se propagan.

**Criterio de verificación:** Comprobar las llamadas al doble y distinguir un fallo de lectura de una respuesta negativa.

**Evidencia TDD:** RED inicial por ausencia de application.availability. GREEN con 17 pruebas de unittest en tests/unit/inventory. Regresión en Docker con PostgreSQL 17 y Python 3.12, `python -m pytest -q -p no:cacheprovider --tb=short --disable-warnings` con 101 pruebas y 19 subpruebas aprobadas, 19 advertencias.

## T-INV-03. Lectura en PostgreSQL

- [x] Completada

**Capa:** Persistencia

**Objetivo:** Implementar la lectura del saldo por clave primaria sin bloquear el producto para escritura.

**Requisitos y criterios asociados:** RF-05 · CA-INV-01, CA-INV-04

**Archivos previstos:** `adapters/outbound/persistence/stock.py`

**Dependencias y restricciones:** T-INV-02 y tabla products existente. No requiere migración adicional.

**Pruebas previstas:** Consultar UUID ausente y saldos conocidos en PostgreSQL. Repetir la lectura desde otra sesión.

**Resultado esperado:** Se devuelve un entero o ausencia sin reservar ni descontar.

**Criterio de verificación:** Contrastar el valor leído con el persistido y verificar que no se emitieron escrituras.

**Evidencia TDD:** RED por lector ausente. PostgreSQL 17 verificó ausencia y saldos cero y positivo en dos sesiones de solo lectura. Regresión Docker con `python -m pytest -q -p no:cacheprovider --tb=short --disable-warnings`, 108 pruebas y 19 subpruebas aprobadas, 19 advertencias.

## T-INV-04. Integración de la incorporación

- [x] Completada

**Capa:** Adaptador consumidor y HTTP

**Objetivo:** Conectar check_availability con Inventory y conservar el contrato de POST /orders/{id}/items.

**Requisitos y criterios asociados:** RF-05 · CA-INV-01, CA-INV-02, CA-INV-03, CA-INV-04

**Archivos previstos:** `app/orders/adapters/outbound/inventory/adapter.py`, `app/orders/application/use_cases.py`, `app/orders/adapters/inbound/http/router.py`

**Dependencias y restricciones:** T-INV-03. Coordinar con Marco la lectura protegida del pedido y con Javier la identidad y la sesión. No activar un adaptador parcial.

**Pruebas previstas:** Cubrir incremento repetido, cantidad no positiva, esquema inválido, identidad ausente, acceso ajeno o ADMIN, pedido ausente, estado incompatible y falta de producto o saldo.

**Resultado esperado:** 200 acumula solo el incremento y conserva precio e impuesto iniciales. El saldo no cambia.

**Criterio de verificación:** Verificar respectivamente 400, 422, 401, 403, 404, 409 y 422 en los rechazos, sin guardar cambios. Ejecutar regresión de Orders.

**Evidencia TDD:** RED con 404 en la ruta y después referencia ORM sin resolver. GREEN con sesión compartida, bloqueo del pedido, permisos y acumulación verificados en test_order_items.py. Regresión Docker con `python -m pytest -q -p no:cacheprovider --tb=short --disable-warnings`, 112 pruebas y 19 subpruebas aprobadas, 32 advertencias.
