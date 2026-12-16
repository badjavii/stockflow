# Tareas · RN-08 · Autorización administrativa de productos

Propuesta pendiente de revisión · Inventory · Gustavo Morales

[Especificación](spec.md) · [Plan](plan.md)

Primer bloque. Establece la base del catálogo. Las rutas internas parten de `app/inventory/`. Las que empiezan por `app/`, `tests/` o `alembic/` parten de la raíz. Coordinar cambios externos antes de ejecutarlos. Aplicar las convenciones Doxygen del proyecto al código Python.

## T-INV-10. Producto e invariantes

- [x] Completada

**Capa:** Dominio

**Objetivo:** Definir Product con UUID, nombre, descripción opcional, precio Decimal y existencias enteras no negativas.

**Requisitos y criterios asociados:** RN-08 · CA-INV-10, CA-INV-11

**Archivos previstos:** `domain/entities.py`, `domain/exceptions.py`

**Dependencias y restricciones:** Mantener el dominio independiente de FastAPI y SQLAlchemy.

**Pruebas previstas:** Construir productos con descripción ausente, precio decimal y saldos negativo, cero y positivo.

**Resultado esperado:** El producto conserva sus valores y rechaza saldos negativos.

**Criterio de verificación:** Comprobar precisión decimal e invariantes sin base de datos.

**Evidencia TDD:** `python -m unittest discover -s tests/unit/inventory` sobre `tests/unit/inventory/test_product.py`. RED con cinco subcasos de saldo inválido aceptados. GREEN con 3 pruebas aprobadas. Tras consolidar imports, regresión con `-v` y 3 pruebas aprobadas. Alcance de dominio.

## T-INV-11. Alta y consultas del catálogo

- [x] Completada

**Capa:** Aplicación

**Objetivo:** Separar puertos de lectura y escritura e implementar CreateProductUseCase, ListProductsUseCase y GetProductUseCase.

**Requisitos y criterios asociados:** RN-08 · CA-INV-10, CA-INV-11, CA-INV-12

**Archivos previstos:** `application/ports/product_repository.py`, `application/use_cases.py`

**Dependencias y restricciones:** T-INV-10. Recibir identidad verificada de Identity. Generar UUID en el servidor.

**Pruebas previstas:** Usar dobles para alta ADMIN, intento CUSTOMER, lista vacía y detalle existente o ausente.

**Resultado esperado:** Solo ADMIN crea. Ambos perfiles leen la cantidad exacta, incluido cero.

**Criterio de verificación:** Comprobar que CUSTOMER no invoca el puerto de escritura y que las consultas no mutan productos.

**Evidencia TDD:** `python -m unittest discover -s tests/unit/inventory`. RED con dos fallos de autorización en alta y lectura. GREEN con 11 pruebas aprobadas. Regresión con `-v` tras centralizar permisos de lectura, 11 aprobadas. Sin HTTP ni base de datos.

## T-INV-12. Persistencia y migración del catálogo

- [x] Completada

**Capa:** Persistencia

**Objetivo:** Crear products con UUID primario, nombre obligatorio, descripción opcional, precio NUMERIC(12,2) y stock INTEGER obligatorio con restricción no negativa. Implementar mapeo y repositorio.

**Requisitos y criterios asociados:** RN-08 · CA-INV-10, CA-INV-11

**Archivos previstos:** `adapters/outbound/persistence/models.py`, `adapters/outbound/persistence/mapper.py`, `adapters/outbound/persistence/repository.py`, `alembic/env.py`, `alembic/versions/`

**Dependencias y restricciones:** T-INV-11. Coordinar metadatos con Javier y revisar referencias huérfanas con Marco antes de una FK compartida. No alterar datos ajenos.

**Pruebas previstas:** Migrar desde cero y desde la revisión vigente. Probar reversión en una base desechable, escritura negativa directa y lectura por UUID.

**Resultado esperado:** Modelo y esquema coinciden. PostgreSQL rechaza saldos negativos.

**Criterio de verificación:** Contrastar metadatos, recuperar precios y saldos en otra sesión y verificar que las tablas previas se conservan.

**Evidencia TDD:** RED en PostgreSQL 17 por ausencia de products. GREEN con migración, reversión, actualización desde 508bfd71d702, comprobación de metadatos, rollback y restricción de saldo. Regresión en Docker con PostgreSQL 17 y Python 3.12, `python -m pytest -q -p no:cacheprovider --tb=short --disable-warnings` con 101 pruebas y 19 subpruebas aprobadas, 19 advertencias.

## T-INV-13. Autenticación y rutas de productos

- [x] Completada

**Capa:** Adaptador HTTP

**Objetivo:** Exponer POST /products, GET /products y GET /products/{id} con identidad verificada y traducción de errores.

**Requisitos y criterios asociados:** RN-08 · CA-INV-09, CA-INV-10, CA-INV-11, CA-INV-12

**Archivos previstos:** `adapters/inbound/http/router.py`, `adapters/inbound/http/schemas.py`, `app/main.py`

**Dependencias y restricciones:** T-INV-11 y T-INV-12. Coordinar con Javier la dependencia OAuth2/JWT y el registro del router.

**Pruebas previstas:** Cubrir JWT ausente, inválido y expirado, rol simulado, saldo negativo, UUID inválido, detalle ausente y consultas de ambos perfiles.

**Resultado esperado:** Alta ADMIN 201, consultas 200, autenticación fallida 401 con desafío Bearer, alta CUSTOMER 403, datos inválidos 422 y producto ausente 404.

**Criterio de verificación:** Contrastar respuestas y comprobar que los rechazos no escriben ni exponen secretos.

**Evidencia TDD:** RED con rutas ausentes (404). GREEN con verificador y repositorio inyectados. Sin Identity se exige 401. La aceptación con JWT real corresponde a T-INV-14. Regresión Docker con `python -m pytest -q -p no:cacheprovider --tb=short --disable-warnings`, 108 pruebas y 19 subpruebas aprobadas, 19 advertencias.

## T-INV-14. Aceptación integrada del catálogo

- [ ] Completada

**Capa:** Integración y regresión

**Objetivo:** Verificar permisos, visibilidad y persistencia con JWT real y PostgreSQL.

**Requisitos y criterios asociados:** RN-08 · CA-INV-09, CA-INV-10, CA-INV-11, CA-INV-12

**Archivos previstos:** `tests/integration/inventory/test_products.py`

**Dependencias y restricciones:** T-INV-13. Requiere Identity integrado y base de pruebas aislada.

**Pruebas previstas:** Crear como ADMIN, consultar con ambos perfiles, intentar alta como CUSTOMER y reiniciar conservando el volumen.

**Resultado esperado:** Ambos perfiles recuperan el mismo UUID y saldo exacto tras el reinicio.

**Criterio de verificación:** Confirmar que el alta denegada no creó filas, revisar respuestas y registros por secretos y ejecutar regresión del catálogo.

**Evidencia TDD:** Parcial. test_products.py verificó permisos con JWT firmado por un verificador de prueba. Tras reiniciar PostgreSQL conservando el volumen, ambos perfiles recuperaron el mismo UUID y saldo. Falta Identity integrado. No hubo RED de catálogo, la prueba pasó desde su primera ejecución. Regresión Docker con `python -m pytest -q -p no:cacheprovider --tb=short --disable-warnings`, 112 pruebas y 19 subpruebas aprobadas, 32 advertencias. Nueva regresión de contrato en test_catalog_token_contract. RED por ausencia de iat en el JWT de prueba. GREEN con firma alterada y esquema incorrecto rechazados sin escrituras ni exposición de tokens. Pytest en PostgreSQL 17 aprobó 123 pruebas y 19 subpruebas con 68 advertencias. Pendiente verificar usuario activo y rol vigente con Identity.
