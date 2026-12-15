# Especificación: Identity & Access

Estado: propuesta. Responsable: Javier Otero (badjavii).

## 1. Objetivo y alcance

El módulo **Identity & Access** gestiona el registro público de clientes, la inicialización controlada del administrador, el almacenamiento seguro de credenciales, la autenticación mediante OAuth2 con tokens JWT y la provisión verificada de identidad y autorización por perfil para el resto de los módulos de StockFlow (**Inventory** y **Orders**).

Su alcance cubre los requisitos funcionales **RF-01** a **RF-04**, los requisitos no funcionales asociados (**RNF-01**, **RNF-02**, **RNF-05** a **RNF-10**), la vinculación con las reglas de negocio **RN-07** y **RN-08**, y las restricciones **RT-01** a **RT-07** establecidas en [requisitos](../requirements.md) y [arquitectura](../../docs/architecture.md).

Esta especificación define **qué** debe satisfacer el módulo y sus criterios observables de aceptación. Las firmas concretas de puertos, clases, modelos de persistencia y adaptadores corresponden a la etapa posterior de planificación (`plan.md`).

## 2. Actores, entidades y relaciones

### Actores

- **Visitante (no autenticado):** usuario externo que solicita el registro público como cliente o la emisión de un token de acceso mediante credenciales.
- **CUSTOMER (cliente autenticado):** usuario registrado con perfil `CUSTOMER` que utiliza su identidad autenticada para consultar catálogo permitido en Inventory y gestionar exclusivamente sus propios pedidos en Orders.
- **ADMIN (administrador autenticado):** usuario con perfil `ADMIN` autorizado para administrar productos en Inventory y consultar pedidos del sistema en Orders.
- **Proceso de arranque / inicialización:** mecanismo del sistema que asegura la existencia idempotente del usuario `ADMIN` inicial a partir de variables de entorno.
- **Módulos consumidores (Inventory y Orders):** módulos de negocio que requieren la identidad autenticada y la verificación de perfil para hacer cumplir sus reglas de autorización y propiedad.

### Entidades y conceptos de dominio

- **Usuario (`User`):** entidad principal del módulo. Se identifica de forma única mediante un `UUID` (clave primaria), posee un correo electrónico único como identificador de acceso, una credencial almacenada exclusivamente como hash seguro Argon2 y un perfil de autorización (`ADMIN` o `CUSTOMER`). *(La inclusión de atributos adicionales como fecha de creación o estado de activación se recoge en las decisiones abiertas).*
- **Perfil de autorización (`Role`):** enumeración cerrada compuesta exclusivamente por `ADMIN` y `CUSTOMER` (**RT-03**).
- **Identidad autenticada:** representación verificada del usuario actual expuesta a los módulos consumidores, compuesta por su `UUID` y su perfil vigente (`ADMIN` o `CUSTOMER`), respaldada por la validación del token y la existencia vigente del usuario.
- **Token de acceso:** credencial JWT de tipo Bearer emitida tras autenticar credenciales válidas, con firma `HS256`, sujeto (`UUID`), perfil y tiempo de expiración configurable.

### Relaciones

- Cada **Usuario** posee exactamente un **Perfil de autorización** (`1 — 1`).
- En el límite entre módulos (**RT-02**), **Orders** vincula cada pedido con su propietario mediante una referencia por clave foránea hacia el `UUID` del **Usuario**, sin acoplar su dominio a la persistencia interna de Identity ni permitir suplantación desde el cliente HTTP.
- **Identity & Access** no depende de entidades ni casos de uso de **Inventory** ni de **Orders**.

## 3. Requerimientos funcionales

### Requisitos base del enunciado (`specs/requirements.md`)

- **RF-01:** Registrar usuarios `CUSTOMER` sin elección pública de `ADMIN`.
- **RF-02:** Crear `ADMIN` inicial desde entorno sin duplicarlo.
- **RF-03:** Autenticar credenciales y emitir JWT; validar identidad y perfil.
- **RF-04:** Autorizar operaciones por perfil (en coordinación con los módulos consumidores).

### Comportamientos derivados y orientaciones propuestas

*Los siguientes elementos concretan el comportamiento esperado de RF-01 a RF-04 para su validación en esta especificación; no sustituyen los identificadores originales del enunciado.*

- **RF-ID-01 *(derivado de RF-01 y RT-02)*:** En el registro público (`POST /auth/register`), asignar automáticamente un `UUID` nuevo, normalizar el correo electrónico como identificador único de acceso, aplicar hash seguro Argon2 a la contraseña antes de persistir y asignar invariablemente el perfil `CUSTOMER`. Rechazar solicitudes que intenten registrar un correo ya existente o adquirir privilegios administrativos.
- **RF-ID-02 *(derivado de RF-02)*:** En la inicialización del administrador desde variables de entorno (`ADMIN_EMAIL` y `ADMIN_PASSWORD`), crear el usuario `ADMIN` si aún no existe en persistencia. Si el administrador ya existe, mantener su registro sin duplicarlo ni restablecer su contraseña automáticamente; si el correo configurado pertenece a un `CUSTOMER` existente, fallar de forma controlada sin elevar sus privilegios.
- **RF-ID-03 *(derivado de RF-03 y RT-03)*:** Autenticar credenciales en el endpoint OAuth2 (`POST /auth/token`), verificando la contraseña contra el hash Argon2 almacenado y emitiendo un JWT firmado con `HS256` que contenga el `UUID` del usuario, su perfil y su expiración configurable (propuesta inicial: 60 minutos).
- **RF-ID-04 *(derivado de RF-03 y RF-04)*:** Al recibir una petición protegida con token Bearer, validar la firma, integridad y vigencia temporal del JWT y comprobar la existencia actual del usuario y su autorización vigente en persistencia antes de entregar la identidad autenticada (`UUID` y perfil) al caso de uso o adaptador consumidor.
- **RF-ID-05 *(derivado de RF-04, RN-07 y RN-08)*:** Proveer mecanismos de autorización reutilizables por perfil para distinguir operaciones exclusivas de `ADMIN`, operaciones permitidas a usuarios autenticados (`CUSTOMER` o `ADMIN`) y verificación de propiedad basada exclusivamente en el `UUID` del usuario autenticado.

## 4. Requerimientos no funcionales

### Requisitos base (`specs/requirements.md`)

- **RNF-01 (Hash seguro de contraseñas):** Todas las contraseñas se almacenan mediante hash Argon2 utilizando las dependencias establecidas (`pwdlib[argon2]`), sin conservar ni exponer texto plano.
- **RNF-02 (Rechazo de tokens ausentes, inválidos o expirados):** Toda operación protegida rechaza peticiones sin token Bearer, con formato inválido, firma incorrecta, expiración vencida o identidad no vigente mediante HTTP `401`.
- **RNF-05 (Persistencia tras reinicio):** Los usuarios registrados y el `ADMIN` inicial persisten en PostgreSQL tras reiniciar los contenedores o el servicio de la API.
- **RNF-06 (Núcleo independiente de FastAPI y ORM):** El dominio y los casos de uso de Identity no importan FastAPI, SQLAlchemy, PyJWT ni bibliotecas concretas de hashing o configuración.
- **RNF-07 (Casos de uso comprobables con dobles de puertos):** Todos los casos de uso del módulo pueden verificarse mediante pruebas unitarias con dobles de prueba en memoria, sin base de datos real ni servidor HTTP.
- **RNF-08 (Ejecución reproducible con Compose):** El flujo de inicialización de `ADMIN`, registro y autenticación opera dentro del entorno Docker Compose (`api` y `db`) usando variables de entorno.
- **RNF-09 (Protección de secretos y datos sensibles):** `JWT_SECRET_KEY`, `ADMIN_PASSWORD`, contraseñas en texto plano y hashes nunca se versionan en Git ni se exponen en respuestas HTTP, errores o trazas.
- **RNF-10 (Contratos HTTP de error coherentes):** El módulo responde con códigos HTTP homogéneos: `401` para autenticación ausente o inválida, `403` para permisos insuficientes, `409` para conflictos de unicidad de correo y códigos de validación coherentes para entradas malformadas.

### Comportamiento no funcional derivado (propuesta)

- **RNF-ID-01 *(derivado de RF-02)*:** La inicialización del `ADMIN` es idempotente y segura ante ejecuciones repetidas, manteniendo un único registro administrativo y evitando degradación o sobrescritura accidental de credenciales existentes.

## 5. Reglas de negocio

### Reglas vinculadas del enunciado (`specs/requirements.md`)

- **RN-07 (Orders / Identity):** El cliente (`CUSTOMER`) consulta y modifica solo pedidos propios. Identity garantiza que el `UUID` suministrado a Orders corresponda al usuario autenticado verificado y no pueda manipularse desde parámetros de la petición.
- **RN-08 (Inventory / Identity):** La administración de productos corresponde solo a `ADMIN`. Identity garantiza la verificación estricta del perfil `ADMIN` para impedir accesos de `CUSTOMER` o usuarios anónimos.

### Reglas específicas propuestas para Identity

- **RN-ID-01 *(propuesta, derivada de RF-01 y RT-03)*:** Todo registro público asigna exclusivamente el perfil `CUSTOMER`. Ningún cliente puede solicitar, seleccionar ni obtener el perfil `ADMIN` a través del registro público.
- **RN-ID-02 *(propuesta, derivada de RF-01)*:** El correo electrónico es único por usuario (comparación normalizada); no se permiten dos cuentas con el mismo correo.
- **RN-ID-03 *(propuesta, derivada de RF-02)*:** El `ADMIN` inicial se crea únicamente desde las variables de entorno configuradas. Si ya existe un `ADMIN` con ese correo, no se duplica ni se restablece su contraseña automáticamente. Si el correo ya pertenece a un `CUSTOMER`, no se elevan sus privilegios.
- **RN-ID-04 *(propuesta, derivada de RT-03)*:** Los únicos perfiles válidos en el sistema son `ADMIN` y `CUSTOMER`.
- **RN-ID-05 *(propuesta, derivada de RF-03 y RNF-02)*:** Durante la autenticación, un correo inexistente y una contraseña incorrecta producen el mismo rechazo genérico (`401`) para evitar enumeración de usuarios.
- **RN-ID-06 *(propuesta, derivada de RF-03 y RF-04)*:** La validez de un token requiere tanto su verificación criptográfica y temporal como la existencia vigente del usuario y su autorización actual en persistencia.

## 6. Restricciones y fuera de alcance

### Restricciones técnicas y metodológicas

- **RT-01:** Backend REST puro en FastAPI sin interfaz gráfica.
- **RT-02:** PostgreSQL 17 con SQLAlchemy 2, Psycopg 3 y Alembic; `UUID` como clave primaria de usuarios y referencias externas correspondientes.
- **RT-03:** Autenticación mediante OAuth2 y JWT (`HS256`); perfiles exclusivos `ADMIN` y `CUSTOMER`.
- **RT-04:** Arquitectura hexagonal dentro de `app/identity/` con núcleo puro desacoplado de adaptadores.
- **RT-05:** Ejecución mediante Docker y Docker Compose (`api` y `db`).
- **RT-06:** Flujo SDD (`spec.md` → `plan.md` → `tasks.md`), TDD (RED → GREEN → Refactor), Git por rama de módulo, `memory.md` y registro de prompts; cumplimiento obligatorio de la convención de documentación Python estilo Doxygen ([convenciones](../../docs/conventions.md)) al implementar.
- **RT-07:** Prohibido versionar secretos (`.env`, claves JWT, credenciales de administrador).
- **Dependencias fijadas:** `PyJWT`, `pwdlib[argon2]`, `email-validator`, `python-multipart`, `pydantic-settings`, `SQLAlchemy`, `psycopg[binary]`, `alembic`, `pytest`, `httpx` según [requirements.txt](../../requirements.txt), sin añadir dependencias nuevas sin coordinación.

### Fuera de alcance

Conforme a [requisitos](../requirements.md) y a las orientaciones aprobadas para el alcance del módulo, quedan explícitamente fuera de alcance:

- Recuperación o restablecimiento de contraseñas y cambio de contraseña por usuario.
- Verificación de correo electrónico.
- Emisión de refresh tokens, rotación de sesiones o listas negras de revocación.
- Administración completa de usuarios (listar, consultar por ID, editar perfil, desactivar o eliminar usuarios desde endpoints administrativos).
- Endpoint de consulta de perfil actual (`/auth/me`), salvo nueva justificación aprobada por el equipo.
- Gestión de roles múltiples por usuario o permisos granulares distintos de `ADMIN` y `CUSTOMER`.

## 7. Criterios de aceptación

### Registro público de clientes

- **CA-ID-01 (Registro válido de cliente — RF-01, RF-ID-01, RNF-01, RNF-09, RT-02):** Dado un correo electrónico válido no registrado y una contraseña conforme a la política acordada, cuando se solicita el registro en `/auth/register`, entonces se persiste un nuevo usuario con `UUID` asignado, correo normalizado, contraseña hasheada con Argon2 y perfil `CUSTOMER`, devolviendo estado `201` con el `UUID`, el correo y el perfil `CUSTOMER`, sin incluir la contraseña ni su hash.
- **CA-ID-02 (Conflicto por correo duplicado — RF-01, RF-ID-01, RN-ID-02, RNF-10):** Dado un usuario ya existente con un correo electrónico (independientemente de mayúsculas o espacios extremos), cuando se intenta registrar otra cuenta con el mismo correo, entonces no se crea ningún registro adicional y se responde `409 Conflict`.
- **CA-ID-03 (Entrada inválida en registro — RF-01, RNF-10):** Dado un correo con formato inválido o una contraseña que incumple la política mínima definida, cuando se solicita el registro, entonces se rechaza la solicitud con error de validación (`422`) y no se persiste usuario alguno.
- **CA-ID-04 (Imposibilidad de escalado a ADMIN en registro — RF-01, RN-ID-01, RT-03):** Cuando una solicitud de registro público intenta incluir un perfil explícito (como `ADMIN`) o atributos adicionales orientados a elevar privilegios, entonces la operación es rechazada o ignora cualquier privilegio solicitado sin crear nunca un usuario `ADMIN`, garantizando que ningún registro público pueda otorgar privilegios administrativos.

### Inicialización del administrador

- **CA-ID-05 (Creación inicial de ADMIN desde entorno — RF-02, RF-ID-02, RN-ID-03, RNF-01):** Dado un entorno con `ADMIN_EMAIL` y `ADMIN_PASSWORD` válidos y una base de datos sin ese usuario, cuando se ejecuta la inicialización del administrador, entonces se crea un único usuario con `UUID`, correo normalizado, hash Argon2 y perfil `ADMIN`.
- **CA-ID-06 (Idempotencia y preservación de credenciales — RF-02, RF-ID-02, RN-ID-03, RNF-ID-01):** Dado que el usuario `ADMIN` inicial ya existe en persistencia, cuando se vuelve a ejecutar la inicialización (por reinicio o ejecución repetida), incluso si cambia `ADMIN_PASSWORD` en el entorno, entonces no se crea un segundo `ADMIN`, no cambia el `UUID` existente y no se restablece automáticamente la contraseña almacenada.
- **CA-ID-07 (No elevación de un CUSTOMER existente — RF-02, RF-ID-02, RN-ID-03):** Dado que ya existe un usuario con perfil `CUSTOMER` registrado con el mismo correo que `ADMIN_EMAIL`, cuando se ejecuta la inicialización del administrador, entonces el sistema falla de forma controlada sin elevar al `CUSTOMER` al perfil `ADMIN`.
- **CA-ID-08 (Fallo controlado ante configuración faltante — RF-02, RNF-09):** Dado que falta `ADMIN_EMAIL` o `ADMIN_PASSWORD` (o están vacíos) cuando aún no existe el `ADMIN` inicial, cuando se ejecuta la inicialización, entonces la operación falla explícitamente sin crear usuario administrativo ni exponer el valor de las variables de entorno en trazas.

### Autenticación y emisión de JWT

- **CA-ID-09 (Autenticación OAuth2 exitosa — RF-03, RF-ID-03, RT-03):** Dado un usuario existente (`CUSTOMER` o `ADMIN`) con credenciales válidas enviadas al endpoint OAuth2 `/auth/token`, cuando se solicita autenticación, entonces se responde `200` con un `access_token` JWT firmado mediante `HS256` y `token_type` Bearer, cuyos claims incluyen el `UUID` del usuario, su perfil y su tiempo de expiración (`60` minutos por defecto configurable).
- **CA-ID-10 (Rechazo uniforme de credenciales inválidas — RF-03, RN-ID-05, RNF-02, RNF-10):** Dado un correo no registrado o una contraseña que no coincide con el hash almacenado, cuando se solicita un token en `/auth/token`, entonces se responde `401 Unauthorized` con un mensaje de error equivalente en ambos casos, sin emitir token ni filtrar si el correo existe.
- **CA-ID-11 (Solicitud de autenticación incompleta — RF-03, RNF-10):** Cuando se invoca `/auth/token` omitiendo los campos requeridos por el flujo OAuth2, entonces la petición se rechaza con error de validación (`422`) sin emitir token.

### Validación de identidad y autorización

- **CA-ID-12 (Resolución válida de identidad vigente — RF-03, RF-ID-04, RN-ID-06):** Dado un token JWT válido, firmado con `HS256`, no expirado y cuyo `UUID` corresponde a un usuario existente con autorización vigente en persistencia, cuando se accede a una operación protegida, entonces se resuelve y entrega al módulo consumidor la identidad verificada con su `UUID` y su perfil actual (`ADMIN` o `CUSTOMER`).
- **CA-ID-13 (Rechazo de tokens ausentes, inválidos o expirados — RF-03, RNF-02, RNF-10):** Cuando una operación protegida recibe una petición sin cabecera Bearer, con esquema distinto a Bearer, con token malformado, con firma inválida o con tiempo de expiración vencido, entonces se rechaza con `401 Unauthorized` antes de ejecutar la lógica del módulo consumidor.
- **CA-ID-14 (Rechazo cuando el usuario no existe o su autorización no está vigente — RF-03, RF-ID-04, RN-ID-06, RNF-02):** Dado un token JWT criptográficamente válido cuyo `UUID` no existe en persistencia o cuyo perfil en el token difiere del perfil vigente almacenado para ese usuario, cuando se invoca una operación protegida, entonces la petición se rechaza con `401 Unauthorized` sin propagar identidad inválida ni privilegios obsoletos.
- **CA-ID-15 (Control de acceso por perfil ADMIN vs CUSTOMER — RF-04, RF-ID-05, RN-08, RNF-10):** Dado un usuario autenticado con perfil `CUSTOMER`, cuando intenta ejecutar una operación restringida a `ADMIN`, entonces recibe `403 Forbidden`; en cambio, un usuario autenticado con perfil `ADMIN` supera dicha verificación.
- **CA-ID-16 (Suministro confiable de identidad para propiedad de recursos — RF-04, RN-07, RT-02):** Dado un `CUSTOMER` autenticado que invoca una operación de módulo consumidor (como crear, modificar o consultar pedidos), entonces Identity provee exclusivamente el `UUID` verificado asociado a su identidad vigente para que el consumidor haga cumplir `RN-07`, impidiendo actuar en nombre de otro `UUID` mediante parámetros de entrada.

### Persistencia, seguridad y arquitectura

- **CA-ID-17 (Almacenamiento seguro y persistencia tras reinicio — RNF-01, RNF-05, RNF-08, RNF-09):** Al inspeccionar los registros persistidos en PostgreSQL tras registrar clientes e inicializar el `ADMIN`, ninguna contraseña se almacena en texto plano (solo hash Argon2); tras reiniciar los servicios en Docker Compose, tanto el `ADMIN` inicial como los clientes registrados conservan sus cuentas y pueden autenticarse con sus credenciales anteriores.
- **CA-ID-18 (Independencia del núcleo y pruebas unitarias sin infraestructura — RNF-06, RNF-07, RT-04):** Todos los casos de uso y reglas de dominio de Identity superan pruebas unitarias ejecutadas con dobles en memoria sin levantar FastAPI ni PostgreSQL, y el código del núcleo permanece libre de dependencias directas hacia el framework web, el ORM o las bibliotecas criptográficas concretas.

---

### Decisiones pendientes de aprobación antes de `plan.md`

Las siguientes definiciones deben quedar aprobadas antes de diseñar la arquitectura detallada, el esquema de base de datos y las firmas de contratos en `specs/identity/plan.md`:

1. **Política exacta de contraseñas y validación de entrada:** confirmar longitud mínima (propuesta: `8` caracteres), longitud máxima para prevenir abuso en hashing Argon2 (propuesta: `128` caracteres), si se rechazan contraseñas compuestas solo por espacios y si el correo se normaliza exclusivamente con `strip().lower()`.
2. **Atributos de la entidad `User`:** confirmar si el modelo mínimo contiene únicamente `id (UUID)`, `email`, `password_hash`, `role` y `created_at` (o sin `created_at`), y si existe algún atributo de estado vigente (p. ej. `is_active` booleano por defecto `True`, aun sin endpoints administrativos de desactivación) que respalde la verificación de "autorización vigente" exigida en `CA-ID-14`.
3. **Comportamiento exacto ante campos extra o `role` en `POST /auth/register`:** confirmar si enviar `role` (o cualquier campo no admitido) debe responder `422 Unprocessable Entity` (esquema estricto sin campos extra) o `403`/`400` específico de negocio, garantizando en cualquier caso `CA-ID-04`.
4. **Representación compartida de errores HTTP (`RNF-10`):** acordar con Inventory y Orders el formato JSON común de errores en toda la API (p. ej. formato estándar de FastAPI `{"detail": ...}` frente a envoltura uniforme `{code, message}`) y confirmar las cabeceras exigidas en `401` (`WWW-Authenticate: Bearer`).
5. **Contratos concretos consumidos por Inventory y Orders:** confirmar antes o al inicio de la planificación:
   - Estructura exacta del objeto de identidad autenticada (`user_id: UUID`, `role: Role`) y cómo se inyecta en dependencias HTTP y casos de uso de Inventory y Orders.
   - Alcance de permisos en `RF-06` de Inventory (qué operaciones de consulta de productos requieren usuario autenticado vs acceso público o restricción por perfil).
   - Nombre de la tabla y columna de clave primaria en PostgreSQL (`users.id`) para la clave foránea de Orders (**RT-02**) y estrategia común de migraciones Alembic.
6. **Momento de ejecución del bootstrap `ADMIN` y manejo de fallo en arranque:** definir si la inicialización del `ADMIN` inicial se ejecuta en el arranque del proceso HTTP (`lifespan` en infraestructura común), mediante comando explícito previo al arranque o en ambos, y qué ocurre con las pruebas de integración sin PostgreSQL si el arranque intenta conectarse automáticamente.
