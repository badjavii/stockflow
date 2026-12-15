# Instrucciones para agentes

Leer en este orden:

1. [Constitución](specs/constitution.md) y [requisitos](specs/requirements.md).
2. [Arquitectura](docs/architecture.md) y [convenciones](docs/conventions.md).
3. [Memoria](memory.md) y spec/plan/tasks del módulo asignado.
4. [Git](docs/git-workflow.md) y [trabajo asistido por IA](docs/agent-workflow.md).

## Reglas de trabajo

- Trabajar únicamente en el módulo y etapa solicitados. En análisis no modificar archivos salvo el registro obligatorio de prompts indicado abajo. No producir spec, plan, tasks y código en una sola instrucción.
- No avanzar de etapa sin revisión y autorización humana. Identificar requisitos no funcionales, restricciones y decisiones abiertas; no inventar requisitos ni cambiar convenciones.
- Para cambios funcionales, escribir pruebas primero, ejecutar RED, implementar lo mínimo, verificar GREEN y refactorizar si hace falta. Informar comandos y resultados reales.
- El núcleo no importa FastAPI ni infraestructura de persistencia. Respetar los contratos entre módulos; no modificar archivos comunes sin coordinar.
- Seguir nombres establecidos, documentación en español y código en inglés. Cumplir obligatoriamente la convención de documentación Python estilo Doxygen definida en [convenciones](docs/conventions.md) durante la implementación de los módulos (encabezados, clases, funciones, constantes `## @brief` y separadores, sin documentar métodos triviales ni `__init__.py` vacíos). Aplicar SRP, DIP, ISP, KISS y YAGNI sin añadir patrones innecesarios.
- No realizar commits, pushes, merges, cambios de rama o instalaciones no autorizados. No modificar main ni reescribir historial.
- No versionar secretos, chats completos sin revisión ni datos reales. No cambiar pruebas para ocultar fallos.
- Responder con cambios, decisiones, resultados y referencias a archivos; no reproducir todo el código. No declarar tareas terminadas sin comprobación.

El integrante dirige y aprueba. La IA de gobernanza asiste en planificación y revisión; el agente ejecutor trabaja bajo autorización. Las herramientas concretas se identifican en el registro real de prompts.

## Registro obligatorio de prompts

Al finalizar cada interacción de trabajo (análisis, SDD, TDD, implementación, revisión o corrección), antes de responder al integrante, añadir una entrada al archivo del módulo de la rama actual:

| Rama | Registro |
| --- | --- |
| javier/identity | docs/prompts/identity.md |
| gustavo/inventory | docs/prompts/inventory.md |
| marco/orders | docs/prompts/orders.md |
| Trabajo transversal autorizado | docs/prompts/project.md |

Leer el archivo y continuar su numeración; añadir al final, sin modificar entradas anteriores. Registrar también las interacciones que terminan en error o quedan pendientes. Excluir saludos y consultas triviales. Esta escritura está autorizada incluso durante análisis o planificación; no autoriza otros cambios ni commits automáticos. Si el entorno es de solo lectura o el agente no puede escribir, informar al integrante y entregar la entrada para que la guarde. No afirmar que se guardó si no se comprobó.

### Redacción y formato

Registrar los prompts con una redacción clara, técnica y concisa, conservando fielmente el propósito, las instrucciones y las restricciones de la solicitud, sin secretos ni código extenso. Documentar en las respuestas los resultados, decisiones y verificaciones reales de forma directa, sin código fuente ni explicaciones innecesarias. Los campos de metadatos se escriben como una lista Markdown para que aparezcan en líneas separadas.

```markdown
## ID-001. Título breve

- **Fecha:** AAAA-MM-DD HH:MM ±HH:MM
- **Agente:** nombre real y modo si aplica
- **Etapa:** análisis / spec / plan / tasks / RED / GREEN / refactor / revisión / configuración inicial

### Prompt
Redacción clara, técnica y concisa que conserve fielmente el propósito, las instrucciones y las restricciones de la solicitud, sin secretos ni código extenso.

### Respuesta
Resultados, decisiones y verificaciones reales de forma directa, con referencias a archivos o resultados cuando aporten información, sin código fuente ni explicaciones innecesarias.

### Observaciones
Decisión del integrante si se conoce; de lo contrario, pendiente de revisión.
```

Usar prefijos ID, INV, ORD y PRJ respectivamente. En el prompt omitir secretos, datos personales no necesarios o bloques extensos de código, con un marcador explícito cuando se omita contenido. No inventar solicitudes, decisiones ni resultados. En la respuesta no incluir código fuente, diffs ni transcripciones extensas: describir el cambio y enlazar archivos o indicar comandos y resultados concisos. No inventar fecha, modelo, aprobaciones, SHA o pruebas. Si un dato no está disponible, indicar no registrado o pendiente.

El registro es evidencia del proceso, no autorización para avanzar de etapa. El integrante revisa el contenido antes de incorporarlo al commit de su hito.
