# RN-08 · Autorización administrativa de productos

Estado de propuesta · Responsable de Inventory · Gustavo Morales

## Alcance y trazabilidad

Solo ADMIN puede crear productos y establecer sus existencias iniciales. ADMIN y CUSTOMER pueden consultar el catálogo y el detalle de un producto. El permiso de consulta no concede acceso de escritura.

| Necesidad | Regla | Criterios | Plan | Tareas | Pruebas |
| --- | --- | --- | --- | --- | --- |
| Restringir la administración de productos sin impedir la consulta autenticada | RN-08 | CA-INV-09 a 12 | Pendiente | Pendientes | Pendientes |

## Permisos y contratos HTTP

| Operación | ADMIN | CUSTOMER | Sin identidad válida |
| --- | --- | --- | --- |
| Crear un producto mediante `POST /products` | 201 | 403 | 401 |
| Listar productos mediante `GET /products` | 200 | 200 | 401 |
| Consultar un producto mediante `GET /products/{id}` | 200 | 200 | 401 |

El alta recibe `name` (texto), `description` (texto opcional), `price` (importe decimal) y `stock` (entero no negativo). El servidor asigna el UUID y devuelve el producto creado. El perfil del solicitante procede exclusivamente de su identidad verificada.

El listado devuelve una lista de productos y el detalle devuelve un producto. Cada producto incluye `id` (UUID), `name`, `description` y `price`. ADMIN y CUSTOMER reciben el campo `stock` con la cantidad exacta disponible. Un UUID mal formado produce 422 y un producto inexistente produce 404. Ninguna consulta modifica existencias.

## Autenticación y autorización

1. El adaptador HTTP extrae el token Bearer de OAuth2. Identity valida la firma del JWT con la clave y el algoritmo configurados, su vigencia, el UUID del sujeto y el perfil admitido.
2. Si falta el token, es inválido, ha expirado o no permite identificar al actor, el adaptador responde 401 con `WWW-Authenticate: Bearer`. La solicitud se detiene antes de acceder al catálogo.
3. El caso de uso recibe la identidad verificada con `user_id` (UUID) y `role` (ADMIN o CUSTOMER). Para crear un producto exige ADMIN antes de invocar el puerto de escritura. Si el actor autenticado carece del permiso, el adaptador traduce el rechazo a 403.
4. En una operación autorizada, el caso de uso devuelve los datos permitidos para el perfil. El adaptador construye la respuesta HTTP.

El núcleo aplica la autorización sin depender de FastAPI, JWT, HTTP ni del ORM. Los errores no revelan credenciales ni detalles de persistencia. Las solicitudes rechazadas dejan intactos los productos y sus existencias.

## Criterios de aceptación

| Criterio | Resultado observable |
| --- | --- |
| CA-INV-09 · RNF-02/09 | Un token ausente, inválido o expirado produce 401 en alta y consulta, sin exponer datos protegidos ni credenciales. |
| CA-INV-10 · RN-08 | ADMIN puede crear un producto y recuperarlo por su UUID. CUSTOMER recibe 403 al intentar crearlo, incluso si declara un rol administrativo en la solicitud. |
| CA-INV-11 · RN-08 | Ambos perfiles consultan el catálogo y el detalle sin modificar existencias. Ambos reciben el mismo valor exacto de `stock` para un mismo saldo, incluido cero. |
| CA-INV-12 · RN-08, RNF-06/07 | Al invocar el caso de uso de alta fuera de HTTP con una identidad CUSTOMER, se rechaza la operación sin invocar el puerto de escritura. |
