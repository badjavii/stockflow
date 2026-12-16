# Especificación: Identity & Access

Estado: aprobada. Responsable: Javier Otero (badjavii).

## 1. Objetivo y alcance

El módulo **Identity & Access** gestiona el registro público de clientes, la inicialización controlada del administrador, el almacenamiento seguro de credenciales, la autenticación mediante OAuth2 con tokens JWT y la provisión verificada de identidad y autorización por perfil para el resto de los módulos de StockFlow (**Inventory** y **Orders**).

Su alcance cubre los requisitos funcionales **RF-01** a **RF-04**, los requisitos no funcionales asociados (**RNF-01**, **RNF-02**, **RNF-05** a **RNF-10**), la vinculación con las reglas de negocio **RN-07** y **RN-08**, y las restricciones **RT-01** a **RT-07** establecidas en [requisitos](../requirements.md) y [arquitectura](../../docs/architecture.md).

Esta especificación consolida las decisiones aprobadas por el responsable del módulo y coordinador técnico. La implementación de código, migraciones y pruebas del módulo aún está pendiente de ejecutarse tras la definición de tareas.

## 2. Actores, entidades y relaciones

### Actores

- **Visitante (no autenticado):** usuario externo que solicita el registro público como cliente o la emisión de un token de acceso mediante credenciales.
- **CUSTOMER (cliente autenticado):** usuario activo con perfil `CUSTOMER` que utiliza su identidad autenticada para consultar catálogo permitido en Inventory y crear, modificar, consultar y confirmar exclusivamente sus propios pedidos en Orders.
- **ADMIN (administrador autenticado):** usuario activo con perfil `ADMIN` autorizado para administrar productos en Inventory y consultar pedidos del sistema en Orders, sin adquirir automáticamente operaciones reservadas al cliente propietario.
- **Proceso de arranque / inicialización:** procedimiento explícito previo al arranque normal de la API (y posterior a las migraciones) que asegura la existencia idempotente del usuario `ADMIN` inicial a partir de variables de entorno.
- **Módulos consumidores (Inventory y Orders):** módulos de negocio que consumen la identidad autenticada y las dependencias de autorización para hacer cumplir sus reglas de perfil y propiedad.

### Entidades y conceptos de dominio

- **Usuario (`User`):** entidad principal del módulo. Se identifica de forma única mediante un `UUID` (clave primaria), posee un correo electrónico único normalizado (`strip().lower()`), una credencial almacenada exclusivamente como hash seguro Argon2 (`password_hash` en dominio, mapeado a `hashed_password` en la tabla existente `users`), un perfil de autorización (`ADMIN` o `CUSTOMER`), estado de vigencia (`is_active`, por defecto `True`), fecha de creación en UTC (`created_at`) y los atributos físicos existentes conservados en `users` (`full_name` opcional sin exposición en registro público y `updated_at` en UTC).
- **Perfil de autorización (`Role`):** enumeración cerrada compuesta exclusivamente por `ADMIN` y `CUSTOMER` (**RT-03**).
- **Identidad autenticada (`AuthenticatedUser`):** representación verificada del usuario actual expuesta a los módulos consumidores, compuesta por `user_id: UUID` y `role: Role`, respaldada por la validación del token, la existencia del usuario en persistencia, su estado activo (`is_active`) y la coincidencia de su perfil vigente.
- **Token de acceso:** credencial JWT de tipo Bearer emitida tras autenticar credenciales válidas, con firma `HS256` (clave de al menos 32 bytes generada mediante una fuente aleatoria criptográficamente segura) y claims obligatorios `sub`, `role`, `iat` y `exp` (duración configurable de 60 minutos por defecto).

### Relaciones

- Cada **Usuario** posee exactamente un **Perfil de autorización** (`1 — 1`).
- En el límite entre módulos (**RT-02**), **Orders** vincula cada pedido con su propietario mediante la clave foránea `orders.customer_id` hacia `users.id` (`UUID`), sin acoplar su dominio a la lógica interna de Identity ni permitir suplantación desde el cliente HTTP.
- **Identity & Access** no depende de entidades ni casos de uso de **Inventory** ni de **Orders**.

## 3. Requerimientos funcionales

### Requisitos base del enunciado (`specs/requirements.md`)

- **RF-01:** Registrar usuarios `CUSTOMER` sin elección pública de `ADMIN`.
- **RF-02:** Crear `ADMIN` inicial desde entorno sin duplicarlo.
- **RF-03:** Autenticar credenciales y emitir JWT; validar identidad y perfil.
- **RF-04:** Autorizar operaciones por perfil (en coordinación con los módulos consumidores).

### Comportamientos derivados aprobados

*Los siguientes elementos concretan el comportamiento exigible para RF-01 a RF-04 sin sustituir los identificadores originales del enunciado.*

- **RF-ID-01 *(derivado de RF-01 y RT-02)*:** En el registro público (`POST /auth/register`), asignar automáticamente un `UUID` nuevo y marcas temporales UTC, normalizar el correo electrónico con `strip().lower()` como identificador único de acceso, validar contraseñas de entre `15` y `128` caracteres (sin alterar su contenido ni aceptar contraseñas compuestas exclusivamente por espacios), aplicar hash Argon2 antes de persistir y asignar invariablemente el perfil `CUSTOMER`. Rechazar solicitudes con correo duplicado mediante HTTP `409` y rechazar campos adicionales (incluido `role`) o formatos inválidos mediante HTTP `422`.
- **RF-ID-02 *(derivado de RF-02)*:** En la inicialización explícita del administrador desde variables de entorno (`ADMIN_EMAIL` y `ADMIN_PASSWORD`, validando también la política de 15 a 128 caracteres), crear el usuario `ADMIN` si aún no existe en persistencia. Si el administrador ya existe, mantener su registro de forma idempotente sin duplicarlo ni restablecer su contraseña automáticamente; si el correo configurado pertenece a un `CUSTOMER` existente o ya existe otro `ADMIN` con un correo distinto, fallar de forma controlada sin elevar privilegios ni crear un segundo administrador.
- **RF-ID-03 *(derivado de RF-03 y RT-03)*:** Autenticar credenciales mediante formulario OAuth2 en `POST /auth/token` (`username` interpretado como correo electrónico normalizado y `password`), verificando la contraseña contra el hash Argon2 almacenado y que la cuenta esté activa (`is_active=True`). Emitir un JWT firmado con `HS256` que incluya los claims obligatorios `sub`, `role`, `iat` y `exp` (60 minutos configurables).
- **RF-ID-04 *(derivado de RF-03 y RF-04)*:** Al recibir una petición protegida con token Bearer, validar criptográfica y temporalmente el JWT (firma `HS256`, vigencia `exp` y presencia de claims `sub`, `role`, `iat`, `exp`), y comprobar en persistencia que el usuario existe, está activo (`is_active=True`) y conserva el mismo perfil (`role`) indicado en el token antes de entregar `AuthenticatedUser` al consumidor.
- **RF-ID-05 *(derivado de RF-04, RN-07 y RN-08)*:** Proveer dependencias de autorización diferenciadas y reutilizables: resolución de identidad autenticada (`get_current_user`), restricción exclusiva a administradores (`require_admin`) y restricción exclusiva a clientes (`require_customer` o verificación equivalente), separando las consultas administrativas de las operaciones reservadas al cliente propietario.

## 4. Requerimientos no funcionales

### Requisitos base (`specs/requirements.md`)

- **RNF-01 (Hash seguro de contraseñas):** Todas las contraseñas se almacenan mediante hash Argon2 utilizando `pwdlib[argon2]`, sin conservar ni exponer texto plano.
- **RNF-02 (Rechazo de tokens ausentes, inválidos o expirados):** Toda operación protegida rechaza peticiones sin token Bearer, con esquema inválido, firma incorrecta, claims obligatorios faltantes, expiración vencida, usuario inexistente/inactivo o perfil discordante mediante HTTP `401` con cabecera `WWW-Authenticate: Bearer`.
- **RNF-05 (Persistencia tras reinicio):** Los usuarios registrados y el `ADMIN` inicial persisten en PostgreSQL tras reiniciar los contenedores o el servicio de la API.
- **RNF-06 (Núcleo independiente de FastAPI y ORM):** El dominio y los casos de uso de Identity no importan FastAPI, SQLAlchemy, PyJWT ni bibliotecas concretas de hashing o configuración.
- **RNF-07 (Casos de uso comprobables con dobles de puertos):** Todos los casos de uso del módulo pueden verificarse mediante pruebas unitarias con dobles en memoria, sin base de datos real ni servidor HTTP.
- **RNF-08 (Ejecución reproducible con Compose):** El flujo de migraciones, inicialización explícita de `ADMIN`, registro y autenticación opera dentro del entorno Docker Compose (`api` y `db`) usando variables de entorno.
- **RNF-09 (Protección de secretos y datos sensibles):** `JWT_SECRET_KEY` (clave de al menos 32 bytes generada mediante una fuente aleatoria criptográficamente segura), `ADMIN_PASSWORD`, contraseñas en texto plano y hashes nunca se versionan en Git ni se exponen en respuestas HTTP, errores de validación o logs. Los tokens emitidos se devuelven legítimamente en la respuesta de autenticación exitosa (`POST /auth/token`), impidiendo su exposición involuntaria en errores, logs y otras respuestas.
- **RNF-10 (Contratos HTTP de error coherentes):** El módulo responde utilizando el formato estándar de FastAPI (`{"detail": ...}`): `401` (con `WWW-Authenticate: Bearer`) para autenticación ausente o inválida, `403` para permisos insuficientes, `409` para conflictos de unicidad de correo y `422` para errores de validación o campos no permitidos.

### Comportamiento no funcional derivado

- **RNF-ID-01 *(derivado de RF-02)*:** La inicialización del `ADMIN` es idempotente y segura ante ejecuciones concurrentes (incluso con distintos correos administrativos), garantizando como máximo un usuario `ADMIN` en base de datos mediante restricción única parcial en PostgreSQL y recuperación controlada de conflictos transaccionales.

## 5. Reglas de negocio

### Reglas vinculadas del enunciado (`specs/requirements.md`)

- **RN-07 (Orders / Identity):** El cliente (`CUSTOMER`) consulta y modifica solo pedidos propios. Identity garantiza que el `user_id` (`UUID`) suministrado a Orders corresponda al usuario autenticado verificado y no pueda manipularse desde parámetros de la petición.
- **RN-08 (Inventory / Identity):** La administración de productos corresponde solo a `ADMIN`. Identity garantiza la verificación estricta del perfil `ADMIN` para impedir accesos de `CUSTOMER` o usuarios anónimos.

### Reglas específicas adoptadas para Identity

- **RN-ID-01 *(derivada de RF-01 y RT-03)*:** Todo registro público asigna exclusivamente el perfil `CUSTOMER`. Ningún cliente puede solicitar, seleccionar ni obtener el perfil `ADMIN` a través del registro público.
- **RN-ID-02 *(derivada de RF-01)*:** El correo electrónico se normaliza mediante `strip().lower()` y es único por usuario en todo el sistema.
- **RN-ID-03 *(derivada de RF-02)*:** El `ADMIN` inicial se crea únicamente desde `ADMIN_EMAIL` y `ADMIN_PASSWORD`. Si ya existe un `ADMIN`, no se crea otro (incluso si cambia `ADMIN_EMAIL`) ni se restablece su contraseña automáticamente. Si `ADMIN_EMAIL` corresponde a un `CUSTOMER` existente, no se elevan sus privilegios.
- **RN-ID-04 *(derivada de RT-03)*:** Los únicos perfiles válidos en el sistema son `ADMIN` y `CUSTOMER`.
- **RN-ID-05 *(derivada de RF-03 y RNF-02)*:** Durante la autenticación, un correo inexistente, una contraseña incorrecta o una cuenta inactiva producen el mismo rechazo genérico (`401`) para evitar enumeración de usuarios.
- **RN-ID-06 *(derivada de RF-03 y RF-04)*:** La validez de un token requiere su verificación criptográfica/temporal (`sub`, `role`, `iat`, `exp`), la existencia del usuario en persistencia, su estado activo (`is_active=True`) y la coincidencia de su perfil vigente.
- **RN-ID-07 *(derivada de RF-04, RF-07 a RF-10 y RN-07)*:** Las operaciones de creación, modificación y confirmación de pedidos están reservadas a usuarios `CUSTOMER` autenticados; `ADMIN` puede consultar pedidos del sistema sin adquirir automáticamente permisos de operación de cliente.

## 6. Restricciones y fuera de alcance

### Restricciones técnicas y metodológicas

- **RT-01:** Backend REST puro en FastAPI sin interfaz gráfica.
- **RT-02:** PostgreSQL 17 con SQLAlchemy 2, Psycopg 3 y Alembic; tabla `users` con `id` `UUID` como clave primaria y referencia desde `orders.customer_id`.
- **RT-03:** Autenticación mediante OAuth2 y JWT (`HS256`, clave de longitud mínima de 32 bytes generada mediante fuente aleatoria criptográficamente segura); perfiles exclusivos `ADMIN` y `CUSTOMER`.
- **RT-04:** Arquitectura hexagonal dentro de `app/identity/` con núcleo puro desacoplado de adaptadores y reutilización de la infraestructura SQLAlchemy compartida.
- **RT-05:** Ejecución mediante Docker y Docker Compose (`api` y `db`).
- **RT-06:** Flujo SDD (`spec.md` → `plan.md` → `tasks.md`), TDD (RED → GREEN → Refactor), Git por rama de módulo, `memory.md` y registro de prompts; cumplimiento obligatorio de la convención de documentación Python estilo Doxygen ([convenciones](../../docs/conventions.md)).
- **RT-07:** Prohibido versionar secretos (`.env`, claves JWT, credenciales de administrador).
- **Dependencias fijadas:** mantener [requirements.txt](../../requirements.txt) sin incorporar dependencias nuevas sin coordinación.

### Fuera de alcance

Conforme a [requisitos](../requirements.md) y a las decisiones aprobadas del módulo, quedan explícitamente fuera de alcance:

- Recuperación o restablecimiento de contraseñas y cambio de contraseña por usuario.
- Verificación de correo electrónico.
- Emisión de refresh tokens, rotación de sesiones o listas negras de revocación.
- Administración completa de usuarios (listar, consultar por ID, editar `full_name`, activar/desactivar `is_active` o eliminar usuarios desde endpoints administrativos).
- Endpoint de consulta de perfil actual (`/auth/me`).
- Gestión de roles múltiples por usuario o permisos granulares distintos de `ADMIN` y `CUSTOMER`.

*(Nota: los atributos físicos `full_name`, `is_active` y `updated_at` se conservan de la tabla `users` existente en `develop` para compatibilidad de esquema, sin añadir endpoints ni funcionalidades fuera de este alcance).*

## 7. Criterios de aceptación

### Registro público de clientes

- **CA-ID-01 (Registro válido de cliente — RF-01, RF-ID-01, RNF-01, RNF-09, RT-02):** Dado un correo electrónico válido no registrado y una contraseña de `15` a `128` caracteres que no sea exclusivamente espacios, cuando se solicita el registro en `POST /auth/register`, entonces se persiste un nuevo usuario con `UUID` asignado, correo normalizado (`strip().lower()`), contraseña hasheada con Argon2 (preservando su contenido exacto sin recortar espacios), perfil `CUSTOMER`, `is_active=True` y fechas UTC, devolviendo estado `201` con el `UUID`, el correo y el perfil `CUSTOMER`, sin incluir la contraseña ni su hash.
- **CA-ID-02 (Conflicto por correo duplicado — RF-01, RF-ID-01, RN-ID-02, RNF-10):** Dado un usuario ya existente con un correo electrónico (independientemente de mayúsculas o espacios extremos), cuando se intenta registrar otra cuenta con el mismo correo, entonces no se crea ningún registro adicional, la transacción revierte limpiamente el conflicto y se responde `409 Conflict` en formato `detail`.
- **CA-ID-03 (Entrada inválida en registro — RF-01, RF-ID-01, RNF-09, RNF-10):** Dado un correo con formato inválido o una contraseña menor de `15` caracteres, mayor de `128` caracteres o compuesta exclusivamente por espacios, cuando se solicita el registro, entonces se rechaza la solicitud con HTTP `422`, no se persiste usuario alguno y el error de validación no expone el texto de la contraseña enviada.
- **CA-ID-04 (Imposibilidad de escalado a ADMIN en registro — RF-01, RN-ID-01, RT-03, RNF-10):** Cuando una solicitud a `POST /auth/register` incluye el campo `role` (como `"ADMIN"`) o cualquier otro campo adicional no admitido en el esquema estricto, entonces se rechaza la petición con HTTP `422` sin crear ningún usuario ni otorgar privilegios administrativos.

### Inicialización del administrador

- **CA-ID-05 (Creación inicial de ADMIN desde entorno — RF-02, RF-ID-02, RN-ID-03, RNF-01):** Dado un entorno con `ADMIN_EMAIL` válido y `ADMIN_PASSWORD` conforme a la política de `15` a `128` caracteres (no solo espacios), y una base de datos sin administrador, cuando se ejecuta el procedimiento explícito de inicialización posterior a las migraciones, entonces se crea un único usuario con `UUID`, correo normalizado, hash Argon2, `is_active=True` y perfil `ADMIN`.
- **CA-ID-06 (Idempotencia y preservación de credenciales — RF-02, RF-ID-02, RN-ID-03, RNF-ID-01):** Dado que el usuario `ADMIN` inicial ya existe en persistencia, cuando se vuelve a ejecutar el procedimiento de inicialización (por reinicio o ejecución repetida), incluso si cambia `ADMIN_PASSWORD` en el entorno, entonces no se crea un segundo `ADMIN`, no cambia el `UUID` existente y no se restablece automáticamente la contraseña almacenada.
- **CA-ID-07 (No elevación de un CUSTOMER existente ni duplicación por cambio de correo — RF-02, RF-ID-02, RN-ID-03, RNF-ID-01):** Dado que `ADMIN_EMAIL` coincide con un `CUSTOMER` existente o que ya existe otro `ADMIN` con un correo diferente en base de datos, cuando se ejecuta el procedimiento de inicialización, entonces el sistema falla de forma controlada sin elevar al `CUSTOMER` ni crear un segundo `ADMIN`.
- **CA-ID-08 (Fallo controlado ante configuración inválida o incompleta — RF-02, RNF-09):** Dado que falta `ADMIN_EMAIL` o `ADMIN_PASSWORD`, están vacíos o `ADMIN_PASSWORD` incumple la política de `15` a `128` caracteres, cuando se ejecuta la inicialización, entonces la operación falla explícitamente con error controlado antes de arrancar la API sin crear usuario administrativo ni exponer secretos en trazas o logs.

### Autenticación y emisión de JWT

- **CA-ID-09 (Autenticación OAuth2 exitosa — RF-03, RF-ID-03, RT-03):** Dado un usuario activo (`CUSTOMER` o `ADMIN`) con credenciales válidas enviadas por formulario OAuth2 (`username` y `password`) a `POST /auth/token`, cuando se solicita autenticación, entonces se responde `200` con un `access_token` JWT firmado mediante `HS256` (clave ≥ 32 bytes) y `token_type: "bearer"`, incluyendo obligatoriamente los claims `sub`, `role`, `iat` y `exp` (60 minutos por defecto configurable).
- **CA-ID-10 (Rechazo uniforme de credenciales inválidas — RF-03, RN-ID-05, RNF-02, RNF-10):** Dado un correo no registrado o una contraseña que no coincide con el hash almacenado, cuando se solicita un token en `POST /auth/token`, entonces se responde `401 Unauthorized` (con cabecera `WWW-Authenticate: Bearer` y formato `detail`) con un mensaje equivalente en ambos casos, sin emitir token ni filtrar si el correo existe.
- **CA-ID-11 (Solicitud de autenticación incompleta — RF-03, RNF-10):** Cuando se invoca `POST /auth/token` omitiendo los campos requeridos por el formulario OAuth2, entonces la petición se rechaza con HTTP `422` sin emitir token y sin exponer credenciales en la respuesta.

### Validación de identidad y autorización

- **CA-ID-12 (Resolución válida de identidad vigente — RF-03, RF-ID-04, RN-ID-06):** Dado un token JWT válido firmado con `HS256`, no expirado, con claims obligatorios `sub`, `role`, `iat` y `exp`, cuyo `UUID` corresponde a un usuario existente y activo (`is_active=True`) cuyo perfil en base de datos coincide con `role`, cuando se accede a una operación protegida, entonces `get_current_user` entrega `AuthenticatedUser(user_id, role)` al módulo consumidor.
- **CA-ID-13 (Rechazo de tokens ausentes, inválidos o expirados — RF-03, RNF-02, RNF-10):** Cuando una operación protegida recibe una petición sin cabecera Bearer, con esquema distinto a Bearer, con token malformado, sin alguno de los claims obligatorios (`sub`, `role`, `iat`, `exp`), con firma inválida o expirado, entonces se rechaza con `401 Unauthorized` y cabecera `WWW-Authenticate: Bearer` antes de ejecutar la lógica del consumidor.
- **CA-ID-14 (Rechazo cuando el usuario no existe o su perfil difiere — RF-03, RF-ID-04, RN-ID-06, RNF-02):** Dado un token JWT criptográficamente válido cuyo `UUID` no existe en `users` o cuyo claim `role` difiere del perfil vigente almacenado para ese usuario, cuando se invoca una operación protegida, entonces la petición se rechaza con `401 Unauthorized` y cabecera `WWW-Authenticate: Bearer` sin propagar identidad inválida ni privilegios obsoletos.
- **CA-ID-15 (Control de acceso por perfil ADMIN vs CUSTOMER — RF-04, RF-ID-05, RN-08, RN-ID-07, RNF-10):** Dado un usuario autenticado con perfil `CUSTOMER`, cuando intenta ejecutar una operación restringida mediante `require_admin`, recibe `403 Forbidden`; recíprocamente, un usuario `ADMIN` no satisface `require_customer` (recibe `403 Forbidden`) en operaciones exclusivas de clientes como crear, modificar o confirmar pedidos, manteniendo separados los permisos de consulta administrativa de las operaciones de cliente.
- **CA-ID-16 (Suministro confiable de identidad para propiedad de recursos — RF-04, RN-07, RT-02):** Dado un `CUSTOMER` autenticado que invoca una operación de Orders, Identity provee exclusivamente el `user_id` (`UUID`) verificado asociado a su identidad vigente para hacer cumplir `RN-07`, impidiendo actuar en nombre de otro `UUID` mediante parámetros de entrada.

### Persistencia, seguridad, concurrencia y cuentas inactivas

- **CA-ID-17 (Almacenamiento seguro y persistencia tras reinicio — RNF-01, RNF-05, RNF-08, RNF-09):** Al inspeccionar la tabla `users` en PostgreSQL tras registrar clientes e inicializar el `ADMIN`, ninguna contraseña se almacena en texto plano (solo hash Argon2 en `hashed_password`); tras reiniciar los servicios en Docker Compose, tanto el `ADMIN` inicial como los clientes registrados conservan sus cuentas y pueden autenticarse con sus credenciales anteriores.
- **CA-ID-18 (Independencia del núcleo y protección de secretos — RNF-06, RNF-07, RNF-09, RT-04):** Todos los casos de uso y reglas de dominio de Identity superan pruebas unitarias ejecutadas con dobles en memoria sin levantar FastAPI ni PostgreSQL; el núcleo permanece libre de dependencias externas y rechaza claves JWT menores a 32 bytes de longitud sin exponer contraseñas, hashes, secretos ni tokens involuntariamente en errores, trazas u otras respuestas.
- **CA-ID-19 (Rechazo de cuentas inactivas `is_active=False` — RF-03, RF-ID-03, RF-ID-04, RN-ID-05, RN-ID-06, RNF-02):** Dado un usuario existente en `users` con `is_active=False`, cuando intenta autenticarse en `POST /auth/token` o accede a una operación protegida con un JWT emitido previamente, entonces ambas operaciones se rechazan con `401 Unauthorized` (`WWW-Authenticate: Bearer`) sin emitir token ni resolver `AuthenticatedUser`.
- **CA-ID-20 (Unicidad de ADMIN y seguridad bajo concurrencia — RF-02, RNF-ID-01):** Ante ejecuciones concurrentes del bootstrap de `ADMIN` (incluyendo intentos simultáneos con correos distintos) o registros concurrentes con el mismo correo, la base de datos garantiza mediante restricción única de correo e índice único parcial sobre `role = 'ADMIN'` que exista como máximo un `ADMIN` y sin correos duplicados, recuperando limpiamente las colisiones transaccionales.

---

### Decisiones adoptadas

Las decisiones que permanecían abiertas fueron resueltas y aprobadas por el responsable de Identity y coordinador técnico (Javier Otero), quedando pendientes únicamente su ejecución en código, migraciones y pruebas y su integración final con Inventory y Orders:

1. **Política de contraseñas y normalización:** contraseñas de `15` a `128` caracteres para `CUSTOMER` y `ADMIN`, preservando su contenido exacto (sin `strip()`), rechazando contraseñas compuestas exclusivamente por espacios y normalizando el correo con `strip().lower()`.
2. **Atributos de `User` y modelo existente `users`:** adopción del esquema existente creado en `develop` (`id`, `email`, `hashed_password`, `role`, `full_name`, `is_active`, `created_at`, `updated_at`), mapeando `password_hash` del dominio a `hashed_password`, conservando los campos físicos adicionales sin añadir endpoints fuera de alcance y rechazando cuentas con `is_active=False`.
3. **Rechazo estricto en `/auth/register`:** esquema Pydantic estricto que rechaza `role` o cualquier campo adicional mediante HTTP `422`.
4. **Representación de errores HTTP y seguridad JWT:** formato estándar de FastAPI (`{"detail": ...}`), cabecera `WWW-Authenticate: Bearer` en respuestas `401`, algoritmo `HS256` con clave de al menos 32 bytes generada mediante una fuente aleatoria criptográficamente segura, claims obligatorios `sub`, `role`, `iat`, `exp` y TTL configurable de 60 minutos.
5. **Contratos entre módulos:** exposición de `AuthenticatedUser(user_id: UUID, role: Role)` junto a `get_current_user`, `require_admin` y `require_customer`, referencia persistente `users.id` para `orders.customer_id`, y separación entre permisos administrativos de consulta y operaciones reservadas al `CUSTOMER` propietario.
6. **Bootstrap `ADMIN` y migraciones:** procedimiento explícito posterior a las migraciones y previo al arranque normal de la API en Docker Compose, respaldado por una nueva migración sobre el head actual de Alembic (`508bfd71d702`) para añadir restricciones de perfiles válidos e índice único parcial que garantice como máximo un `ADMIN`.
