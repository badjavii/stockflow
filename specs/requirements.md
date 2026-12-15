# Requisitos

Línea base de análisis, derivada del enunciado del proyecto final. Los identificadores RF, RNF y RT son del equipo; RN conserva la numeración del docente. Cada responsable revisa y concreta los criterios en su spec.md antes de planificar.

## Funcionales

| ID | Requisito | Módulo | Fuente |
| --- | --- | --- | --- |
| RF-01 | Registrar usuarios CUSTOMER sin elección pública de ADMIN | Identity | §5.1 |
| RF-02 | Crear ADMIN inicial desde entorno sin duplicarlo | Identity | §5.2 |
| RF-03 | Autenticar credenciales y emitir JWT; validar identidad y perfil | Identity | §11 |
| RF-04 | Autorizar operaciones por perfil | Identity y módulos consumidores | §6 |
| RF-05 | Crear productos como ADMIN con nombre, descripción opcional, precio y cantidad | Inventory | §8 |
| RF-06 | Consultar productos, detalle y disponibilidad según permisos | Inventory | §§6,8 |
| RF-07 | Crear pedidos propios con UUID, fecha, estado, elementos y total | Orders | §9 |
| RF-08 | Agregar productos y cantidades a pedidos propios | Orders | §§6,9 |
| RF-09 | Consultar pedidos propios y permitir a ADMIN consultar pedidos del sistema | Orders | §6 |
| RF-10 | Confirmar pedidos propios y descontar stock conforme a RN | Orders, Inventory | §§9,10 |

## No funcionales

| ID | Requisito | Verificación prevista | Origen |
| --- | --- | --- | --- |
| RNF-01 | Contraseñas almacenadas mediante hash seguro | Inspección y prueba de persistencia | §5 |
| RNF-02 | Rechazo de tokens ausentes, inválidos o expirados | Pruebas de autenticación | §11; expiración como criterio de seguridad |
| RNF-03 | Confirmación atómica, sin cambios parciales si falla | Prueba de rollback | Derivado de RN-03/04 |
| RNF-04 | Sin stock negativo ni doble descuento ante concurrencia | Prueba concurrente en PostgreSQL | Derivado de RN-03/04/05 |
| RNF-05 | Persistencia tras reinicio | Prueba de reinicio de servicios | §12 |
| RNF-06 | Núcleo independiente de FastAPI y ORM | Revisión de dependencias | §14 |
| RNF-07 | Casos de uso comprobables con dobles de puertos | Pruebas unitarias | Derivado de §§14,16 |
| RNF-08 | Ejecución reproducible con Compose | Construcción y arranque local | §22 |
| RNF-09 | No versionar secretos ni exponer contraseñas o tokens sensibles en logs | Revisión de repositorio y respuestas | §23 y criterio propuesto |
| RNF-10 | Contratos HTTP de error coherentes | Pruebas de endpoints | §13; formato por acordar |

## Reglas de negocio

| ID | Regla | Responsable |
| --- | --- | --- |
| RN-01 | Cantidad agregada mayor que cero | Orders |
| RN-02 | No confirmar un pedido vacío | Orders |
| RN-03 | No confirmar si falta stock de algún producto | Orders / Inventory |
| RN-04 | Descontar cantidades al confirmar correctamente | Orders / Inventory |
| RN-05 | No confirmar un pedido ya confirmado | Orders |
| RN-06 | Total a partir de precios y cantidades | Orders |
| RN-07 | Cliente consulta y modifica solo pedidos propios | Orders / Identity |
| RN-08 | Administración de productos solo ADMIN | Inventory / Identity |

## Restricciones

| ID | Restricción | Fuente |
| --- | --- | --- |
| RT-01 | FastAPI como adaptador HTTP y backend sin interfaz gráfica | §§1,13,27 |
| RT-02 | PostgreSQL; UUID como PK en usuarios, productos, pedidos y elementos; FK correspondientes | §§7,12 |
| RT-03 | OAuth2 y JWT; perfiles exclusivos ADMIN y CUSTOMER | §§5,11 |
| RT-04 | Arquitectura hexagonal | §14 |
| RT-05 | Docker y Compose con API y PostgreSQL | §22 |
| RT-06 | SDD, TDD, Git/GitHub, memoria y registro de prompts | §§15–20 |
| RT-07 | Sin secretos versionados | §23 |

No se requieren pagos, facturación, envíos, cloud, recuperación de contraseña, verificación de correo ni administración completa de usuarios. Las rutas equivalentes sugeridas son /auth/register, /auth/token, /products, /products/{id}, /orders, /orders/{id}, /orders/{id}/items y /orders/{id}/confirm. Debe contemplarse también consulta de pedidos por perfil.

Fuente: UCAB, Desarrollo de APIs con Python, Proyecto Final: API de Gestión de Pedidos y Stock, §§4–23. El PDF se conserva en el equipo. Los criterios y decisiones no especificados se acuerdan antes de implementar; no se fijan métricas arbitrarias.
