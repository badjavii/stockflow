# Plan de implementación · RN-08 · Autorización administrativa de productos

Propuesta pendiente de revisión · Inventory · Gustavo Morales

Especificación de referencia [RN-08](spec.md).

## 1. Organización del módulo

En `app/inventory`, organizar el catálogo en cuatro responsabilidades.

- Dominio · entidad `Product` con UUID, nombre, descripción opcional, precio Decimal y existencias enteras no negativas.
- Aplicación · casos de uso `CreateProductUseCase`, `ListProductsUseCase` y `GetProductUseCase`, con puertos de lectura y escritura separados.
- Entrada HTTP · router FastAPI, esquemas de solicitud y respuesta, obtención de identidad y traducción de errores.
- Salida PostgreSQL · modelo SQLAlchemy, conversión entre modelo y entidad y repositorio inyectado.

## 2. Responsabilidades y contratos

| Operación | Entrada | Resultado autorizado |
| --- | --- | --- |
| `POST /products` | `name`, `description` opcional, `price` y `stock` | Solo ADMIN. 201 con UUID generado por el servidor y datos persistidos. |
| `GET /products` | Identidad autenticada | ADMIN y CUSTOMER. 200 con una lista, vacía cuando no existen productos. |
| `GET /products/{id}` | Identidad y UUID del producto | ADMIN y CUSTOMER. 200 con el producto, 404 si falta y 422 si el UUID es inválido. |

El listado y el detalle incluyen `id`, `name`, `description`, `price` y `stock`. Ambos perfiles reciben la cantidad exacta, incluso cero. Una solicitud de alta con existencias negativas se rechaza con 422 sin escritura.

## 3. Patrones y decisiones de diseño

Identity valida firma, algoritmo, vigencia, UUID del sujeto y perfil del JWT. El adaptador devuelve 401 con `WWW-Authenticate: Bearer` si falla la autenticación. El núcleo recibe únicamente identidad verificada con UUID y rol.

El caso de uso de alta exige ADMIN antes de invocar el repositorio. Una identidad CUSTOMER produce un error de autorización traducido a 403, aunque declare otro rol en el cuerpo. Las consultas solo requieren identidad válida de uno de los perfiles admitidos. Evitar credenciales en errores y registros.

La entidad protege el saldo no negativo. Mantener Decimal de extremo a extremo y separar la representación HTTP del modelo ORM.

## 4. Estrategia de persistencia

Crear mediante Alembic la tabla `products` con `id` UUID como clave primaria, `name` TEXT obligatorio, `description` TEXT nullable, `price` NUMERIC(12,2) obligatorio y `stock` INTEGER obligatorio con restricción de saldo no negativo.

Integrar los metadatos de Inventory en Alembic y encadenar la revisión al único extremo vigente, actualmente `508bfd71d702`. Verificar creación desde cero y actualización sobre la base existente. Ensayar la reversión en una base desechable. El repositorio guarda dentro de la transacción del caso de uso y no confirma por cuenta propia.

La columna de producto de los ítems de Orders ya usa UUID y carece de restricción referencial. Coordinar con Orders la revisión de referencias huérfanas antes de incorporar una clave foránea en una migración compartida. No borrar ni inventar productos para resolver referencias.

## 5. Estrategia de pruebas

Aplicar TDD con dobles de repositorio e identidad para aislar permisos. Verificar la integración HTTP con Identity y la persistencia en PostgreSQL.

| Criterio | Verificación prevista |
| --- | --- |
| CA-INV-09 | Token ausente, inválido o expirado devuelve 401 y desafío Bearer sin revelar credenciales. |
| CA-INV-10 | ADMIN crea y recupera un UUID persistente. CUSTOMER recibe 403 incluso con rol simulado. Rechazar saldo negativo y comprobar la restricción en PostgreSQL. |
| CA-INV-11 | Comparar listado y detalle para ambos perfiles con saldos positivos y cero. Cubrir lista vacía, UUID mal formado y producto inexistente. |
| CA-INV-12 | Invocar el caso de uso sin HTTP como CUSTOMER y comprobar que nunca llama al puerto de escritura. |

Verificar que la migración no altera las tablas existentes, que los datos sobreviven al reinicio y que la metadata coincide con el esquema resultante.

## 6. Dependencias con otros módulos

Coordinar con Javier el contrato de identidad, la sesión, la composición en FastAPI y la integración de metadatos en Alembic. Coordinar con Marco la referencia de productos en los ítems. Las pruebas con identidad simulada solo acreditan el comportamiento aislado. La aceptación integrada requiere JWT real y persistencia PostgreSQL.
