# Registro de prompts: inventory

Sin interacciones de desarrollo registradas.

<!-- Añadir entradas siguiendo AGENTS.md; prefijo INV. -->

## INV-001. Entorno local de OpenCode y FreeLLMAPI

- **Fecha:** 2026-12-16 14:57 -04:00
- **Agente:** Codex
- **Etapa:** configuración inicial

### Prompt
Preparar Docker Compose con FreeLLMAPI y OpenCode, con el repositorio como directorio de trabajo y sin incluir la configuración en el push.

### Respuesta
Se creó .local/docker-compose.yml con la raíz montada en /workspace para OpenCode y una clave de cifrado local para FreeLLMAPI. Se conservó el Compose compartido. Docker Compose config validó ambos servicios y se comprobó el montaje y el JSON del proveedor. Git check-ignore confirmó la exclusión de los archivos locales. No se iniciaron contenedores.

### Observaciones
Pendiente de revisión y de configurar las credenciales del proveedor.

## INV-002. Especificaciones del flujo de pedidos e inventario

- **Fecha:** 2026-12-16 15:20 -04:00
- **Agente:** Codex
- **Etapa:** spec

### Prompt
Redactar exclusivamente las especificaciones de RF-05 y RF-06 en pedidos, RN-08 y contrato de stock según el contexto suministrado, con arquitectura hexagonal, contratos, concurrencia, errores, criterios verificables y trazabilidad SDD. Excluir planificación, tareas, pruebas, código, comandos y pasos posteriores.

### Respuesta
Se redactaron cuatro apartados en specs/inventory/spec.md y se documentó la equivalencia local de agregar ítems y confirmar con RF-08 y RF-10 de la línea base. Se verificaron cuatro filas de trazabilidad y 17 criterios únicos consecutivos. No se modificaron requisitos compartidos ni se avanzó de etapa.

### Observaciones
Propuesta pendiente de revisión, incluida la diferencia de numeración.

## INV-003. Separación por requisito funcional

- **Fecha:** 2026-12-16 15:22 -04:00
- **Agente:** Codex
- **Etapa:** spec

### Prompt
Separar los requisitos en dos documentos nombrados según el RF correspondiente.

### Respuesta
Se sustituyó specs/inventory/spec.md por RF-05.md con RN-08 y RF-06.md con el contrato de stock en el mismo directorio. Se verificó que los 17 criterios originales aparecen una sola vez y que se conserva el contenido de ambas especificaciones.

### Observaciones
Pendiente de revisión.

## INV-004. Especificaciones independientes

- **Fecha:** 2026-12-16 15:26 -04:00
- **Agente:** Codex
- **Etapa:** spec

### Prompt
Eliminar las menciones cruzadas entre ambos documentos para que cada uno pueda leerse por separado.

### Respuesta
Se eliminaron los enlaces mutuos y se ajustaron el alcance, la trazabilidad y la descripción de la validación de stock. Se comprobó que cada archivo omite el identificador del otro y que se mantienen los 17 criterios.

### Observaciones
Pendiente de revisión.

## INV-005. Alcance individual de cada requisito

- **Fecha:** 2026-12-16 15:28 -04:00
- **Agente:** Codex
- **Etapa:** spec

### Prompt
Eliminar las menciones a otros requisitos funcionales y centrar cada documento en su propia operación.

### Respuesta
Se retiraron las equivalencias externas y la sección de administración del catálogo con sus cuatro criterios. Se conservó el contrato de stock aplicable a la confirmación. Se verificó que cada documento contiene únicamente su propio identificador funcional.

### Observaciones
Pendiente de revisión.

## INV-006. Especificación administrativa independiente

- **Fecha:** 2026-12-16 15:29 -04:00
- **Agente:** Codex
- **Etapa:** spec

### Prompt
Separar la sección de autorización administrativa en su propia especificación.

### Respuesta
Se creó specs/inventory/RN-08.md con permisos por perfil, autenticación JWT, autorización, contratos HTTP y criterios CA-INV-09 a 12. Se verificó que no contiene referencias a otros requisitos funcionales y que los 17 criterios del conjunto aparecen una sola vez.

### Observaciones
Pendiente de revisión la visibilidad de existencias exactas para CUSTOMER.

## INV-007. Actualización desde develop

- **Fecha:** 2026-12-16 15:34 -04:00
- **Agente:** Codex
- **Etapa:** configuración inicial

### Prompt
Actualizar la rama actual desde develop antes de iniciar la planificación.

### Respuesta
El primer pull se detuvo por el rebase configurado y los cambios locales. Git pull con --no-rebase --ff-only origin develop actualizó gustavo/inventory de 5fa9e73 a 19af248 sin conflictos. Se conservaron las tres especificaciones locales y el registro. No se inició la planificación.

### Observaciones
Actualización solicitada por el integrante.

## INV-008. Planes por especificación

- **Fecha:** 2026-12-16 15:35 -04:00
- **Agente:** Codex
- **Etapa:** plan

### Prompt
Proponer un plan por especificación, integrando Orders y conservando los contratos de develop.

### Respuesta
Se presentaron tres propuestas en conversación, sin escribir archivos por el modo de planificación.

### Observaciones
El integrante eligió mostrar el stock exacto a ambos perfiles.

## INV-009. Revisión de discrepancias

- **Fecha:** 2026-12-16 15:40 -04:00
- **Agente:** Codex
- **Etapa:** plan

### Prompt
Corregir las especificaciones que contradigan el plan.

### Respuesta
Se identificaron diferencias en estados, importes, errores, reservas y visibilidad. Se propuso una corrección documental sin escritura por el modo de planificación.

### Observaciones
Pendiente de ejecución al cerrar esa interacción.

## INV-010. Alineación de especificaciones

- **Fecha:** 2026-12-16 15:42 -04:00
- **Agente:** Codex
- **Etapa:** spec

### Prompt
Ejecutar el plan de corrección documental.

### Respuesta
Se actualizaron RF-05.md, RF-06.md y RN-08.md. Se comprobaron 17 criterios únicos y se documentaron las garantías pendientes y la falta de traducción HTTP para un producto ausente al confirmar.

### Observaciones
Pendiente de revisión.

## INV-011. Planes individuales de implementación

- **Fecha:** 2026-12-16 15:45 -04:00
- **Agente:** Codex
- **Etapa:** plan

### Prompt
Redactar un plan de implementación independiente por cada requisito funcional y por la regla administrativa.

### Respuesta
Se crearon plan-RF-05.md, plan-RF-06.md y plan-RN-08.md en specs/inventory. Se verificaron las seis secciones de la plantilla y la correspondencia de los 17 criterios con sus especificaciones. Se identificaron dependencias con Orders, Identity e infraestructura sin modificar código.

### Observaciones
Planes pendientes de revisión. Falta acordar con Orders la respuesta HTTP ante producto ausente durante la confirmación.

## INV-012. Organización documental por requisito

- **Fecha:** 2026-12-16 15:48 -04:00
- **Agente:** Codex
- **Etapa:** revisión

### Prompt
Agrupar cada requisito en su propia carpeta y renombrar sus documentos como spec.md y plan.md sin mezclar contenidos.

### Respuesta
Se organizaron RF-05, RF-06 y RN-08 en carpetas independientes dentro de specs/inventory. Se comprobó que las especificaciones permanecen idénticas y que solo cambió el enlace relativo de cada plan.

### Observaciones
Pendiente de revisión.

## INV-013. Revisión de planes y propuesta de tareas

- **Fecha:** 2026-12-16 15:50 -04:00
- **Agente:** Codex
- **Etapa:** tasks

### Prompt
Revisar los planes de Inventory y proponer un task.md por requisito en la carpeta correspondiente.

### Respuesta
Se revisaron los tres planes y la plantilla. Se propusieron 14 tareas con trazabilidad a 17 criterios. El modo de planificación impidió guardar archivos durante esa interacción.

### Observaciones
Pendiente de ejecución al cierre de la propuesta.

## INV-014. Documentos de tareas por requisito

- **Fecha:** 2026-12-16 15:52 -04:00
- **Agente:** Codex
- **Etapa:** tasks

### Prompt
Aplicar la propuesta de generación de los tres documentos de tareas.

### Respuesta
Se crearon los task.md de RF-05, RF-06 y RN-08. Se verificaron 14 tareas únicas pendientes y la cobertura de los 17 criterios frente a cada plan y especificación. Las sumas SHA-256 de los seis documentos previos permanecieron iguales.

### Observaciones
Documentos pendientes de revisión. Sin ejecución de pruebas funcionales.

## INV-015. Publicación del hito documental de Inventory

- **Fecha:** 2026-12-16 15:54 -04:00
- **Agente:** Codex
- **Etapa:** revisión

### Prompt
Crear un commit descriptivo y publicarlo en la rama actual.

### Respuesta
Se verificó la rama gustavo/inventory y se delimitaron los cambios a nueve documentos de Inventory y su registro de prompts. Git confirmó la exclusión del Compose local. El resultado de la publicación queda reflejado en el historial remoto.

### Observaciones
El integrante autorizó el commit y el push en la rama actual.

## INV-016. Diseño del árbol local

- **Fecha:** 2026-12-16 15:57 -04:00
- **Agente:** Codex
- **Etapa:** plan

### Prompt
Diseñar un árbol local con cada requisito como raíz y nodos comunes para tareas similares.

### Respuesta
Se revisaron los tres archivos de tareas y se propusieron siete nodos y dos diagramas. El modo de planificación aplazó el registro.

### Observaciones
El integrante eligió Markdown con Mermaid y nodos compartidos sin fusionar tareas.

## INV-017. Árbol local de Inventory

- **Fecha:** 2026-12-16 16:00 -04:00
- **Agente:** Codex
- **Etapa:** plan

### Prompt
Generar el plan local de seguimiento acordado.

### Respuesta
Se creó .local/inventory/task-tree.md. Se comprobaron referencias a las fuentes, 14 tareas, 17 criterios, dependencias sin ciclos y exclusión de Git. No se renderizaron los diagramas.

### Observaciones
Seguimiento manual pendiente de revisión.

## INV-018. Producto e invariantes de dominio

- **Fecha:** 2026-12-16 16:03 -04:00
- **Agente:** Codex
- **Etapa:** GREEN

### Prompt
Comenzar la implementación de Inventory siguiendo las dependencias del árbol local.

### Respuesta
Se implementó T-INV-10 en el worktree separado. Se usó unittest porque pytest no estaba disponible. RED con cinco subcasos fallidos antes de validar el saldo. GREEN y regresión con tres pruebas aprobadas. Se actualizó RN-08/task.md y una copia local del árbol. Se conservaron las entradas INV-016 e INV-017 del directorio original.

### Observaciones
Primera fase pendiente de revisión humana. Sin cambios en módulos externos.

## INV-019. Fase 2 de Inventory

- **Fecha:** 2026-12-16 16:05 -04:00
- **Agente:** Codex
- **Etapa:** refactor

### Prompt
Continuar con la fase siguiente del árbol local de tareas.

### Respuesta
Se implementaron T-INV-01 y T-INV-11 con la regla de disponibilidad, puertos de catálogo y casos de uso de alta, listado y detalle. Unittest detectó seis fallos de comportamiento en RED. GREEN y regresión registraron 11 pruebas aprobadas. Se actualizaron las tareas y el árbol local.

### Observaciones
Se usaron dobles de identidad y persistencia. La integración real queda fuera de esta fase.

## INV-020. Disponibilidad, demanda y persistencia del catálogo

- **Fecha:** 2026-12-16 16:14 -04:00
- **Agente:** Codex
- **Etapa:** GREEN

### Prompt
Continuar con la fase 3 del árbol local. Integrar los metadatos de Inventory en Alembic según la coordinación confirmada.

### Respuesta
Se implementaron T-INV-02, T-INV-05 y T-INV-12. RED por servicio ausente, seis fallos de demanda y tabla products ausente. Tras fallar el DNS de Docker, se construyó la imagen con paquetes descargados en .local. Unittest aprobó 17 pruebas y pytest en PostgreSQL 17 desechable aprobó 101 pruebas y 19 subpruebas con 19 advertencias. Se verificaron migración, reversión y metadatos. Se actualizaron tareas y árbol local.

### Observaciones
El integrante confirmó la coordinación de alembic/env.py. No se modificó la referencia de Orders a productos.

## INV-021. Lectura de stock, reservas y rutas de productos

- **Fecha:** 2026-12-16 16:18 -04:00
- **Agente:** Codex
- **Etapa:** refactor

### Prompt
Continuar con la fase 4 y registrar las rutas con un verificador inyectable que deniegue el acceso cuando falte Identity.

### Respuesta
Se implementaron T-INV-03, T-INV-06 y T-INV-13. Se verificó la lectura en dos sesiones PostgreSQL de solo lectura y se corrigió el doble conteo de reservas parciales. La regresión en Docker aprobó 108 pruebas y 19 subpruebas con 19 advertencias. Se actualizaron las tareas y el árbol local.

### Observaciones
El integrante autorizó el registro en app/main.py. La autenticación real y la escritura transaccional siguen pendientes.

## INV-022. Publicación de fases 1 a 4 e integración de fase 5

- **Fecha:** 2026-12-16 16:24 -04:00
- **Agente:** Codex
- **Etapa:** revisión

### Prompt
Publicar el avance en gustavo/inventory y continuar con la fase 5. Integrar Orders con sesión compartida y usar JWT firmado solo en pruebas, manteniendo pendiente Identity.

### Respuesta
Se verificó en el remoto el commit a69f1e8 de las fases 1 a 4. Se implementaron T-INV-04 y T-INV-07 en el worktree separado. Se corrigió la referencia ORM a usuarios y se aislaron las rutas simuladas en la aplicación de pruebas. Pytest en Docker aprobó 112 pruebas y 19 subpruebas con 32 advertencias. Se comprobó persistencia con ambos perfiles tras reiniciar PostgreSQL 17.

### Observaciones
T-INV-14 pendiente del verificador de Identity. La fase 5 no se publicó.

## INV-023. Publicación de fase 5 y confirmación transaccional

- **Fecha:** 2026-12-16 16:27 -04:00
- **Agente:** Codex
- **Etapa:** GREEN

### Prompt
Publicar el avance y continuar con la fase 6. Responder 422 cuando un producto del pedido ya no esté disponible.

### Respuesta
Se verificó el commit 83e92d5 en origin/gustavo/inventory. T-INV-08 integra confirmación, bloqueo y descuento en una transacción. RED con cinco fallos y GREEN con 117 pruebas y 19 subpruebas aprobadas en PostgreSQL 17, con 48 advertencias. Se comprobó la reversión ante fallo de commit y se registró el contrato 422.

### Observaciones
Fase 6 local sin publicar. Pendientes T-INV-09 y la aceptación con Identity de T-INV-14.

## INV-024. Publicación de fase 6 y regresión de fase 7

- **Fecha:** 2026-12-16 16:30 -04:00
- **Agente:** Codex
- **Etapa:** revisión

### Prompt
Publicar el avance de fase 6 y continuar con la fase siguiente del árbol local.

### Respuesta
Se verificó el commit 0a88b68 en origin/gustavo/inventory. T-INV-09 añadió pruebas de líneas repetidas y tres carreras en PostgreSQL 17. Pytest aprobó 122 pruebas y 19 subpruebas con 65 advertencias. Una verificación local adicional confirmó que el pedido y los saldos permanecieron idénticos tras reiniciar PostgreSQL conservando el volumen.

### Observaciones
Fase 7 local sin publicar. T-INV-14 sigue pendiente de Identity.

## INV-025. Publicación de fase 7 y revisión de Identity

- **Fecha:** 2026-12-16 16:32 -04:00
- **Agente:** Codex
- **Etapa:** revisión

### Prompt
Publicar la fase 7 y continuar con la siguiente tarea pendiente.

### Respuesta
Se verificó f59760d en origin/gustavo/inventory. Las referencias actualizadas de develop y javier/identity no incluyen el verificador real. Se corrigió la ausencia de iat en los JWT de prueba tras RED. La regresión en PostgreSQL 17 aprobó 123 pruebas y 19 subpruebas con 68 advertencias. Se verificó el rechazo de credenciales inválidas sin crear productos.

### Observaciones
T-INV-14 permanece abierta por la integración de Identity. Cambios posteriores al push solo locales.

## INV-026. Alcance de la integración pendiente

- **Fecha:** 2026-12-16 16:34 -04:00
- **Agente:** Codex
- **Etapa:** revisión

### Prompt
Determinar si completar el verificador de Identity bastaría para cerrar el proyecto.

### Respuesta
Se distinguió el cierre de Inventory mediante integración y aceptación de Identity de las rutas y verificaciones pendientes del proyecto completo.

### Observaciones
Registro diferido por el modo de planificación.

## INV-027. Registro de rutas implementadas

- **Fecha:** 2026-12-16 16:35 -04:00
- **Agente:** Codex
- **Etapa:** revisión

### Prompt
Comprobar si las rutas del trabajo realizado están registradas.

### Respuesta
La revisión de app/main.py y los routers confirmó tres rutas de productos y dos de pedidos registradas. La creación y consulta de pedidos están en el router de pruebas. El verificador predeterminado deniega acceso.

### Observaciones
Pendiente la integración con Identity.

## INV-028. Publicación y solicitud de integración

- **Fecha:** 2026-12-16 16:36 -04:00
- **Agente:** Codex
- **Etapa:** revisión

### Prompt
Publicar los cambios en gustavo/inventory y abrir un pull request hacia develop.

### Respuesta
Se revisaron los cuatro archivos pendientes y se comprobó que Git no reportó errores de formato. Se preparó la publicación de las pruebas del contrato JWT y la documentación de la dependencia pendiente de Identity.

### Observaciones
El integrante autorizó el push y la creación del PR, sin merge.

## INV-029. Revisión de tareas de Inventory

- **Fecha:** 2026-12-16 16:42 -04:00
- **Agente:** Codex
- **Etapa:** revisión

### Prompt
Revisar todos los RF y RN de Inventory, marcar las tareas completadas, hacer commit y presentar los cambios a develop mediante PR.

### Respuesta
Tras sincronizar la rama, se verificaron 13 de 14 tareas ya marcadas en los tres archivos task.md. Se actualizó el resumen de Inventory y el árbol local. T-INV-14 requiere Identity integrado. Faltaba FastAPI en el intérprete local. En Docker, pytest de tests/unit/inventory aprobó 24 pruebas y 19 subpruebas con 5 advertencias. Se identificó el PR #8 abierto hacia develop.

### Observaciones
Publicación autorizada en el PR existente. Revisión humana pendiente.
