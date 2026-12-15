# Instrucciones para agentes

Leer en este orden:

1. [Constitución](specs/constitution.md) y [requisitos](specs/requirements.md).
2. [Arquitectura](docs/architecture.md) y [convenciones](docs/conventions.md).
3. [Memoria](memory.md) y spec/plan/tasks del módulo asignado.
4. [Git](docs/git-workflow.md) y [trabajo asistido por IA](docs/agent-workflow.md).

## Reglas de trabajo

- Trabajar únicamente en el módulo y etapa solicitados. En análisis no modificar archivos. No producir spec, plan, tasks y código en una sola instrucción.
- No avanzar de etapa sin revisión y autorización humana. Identificar requisitos no funcionales, restricciones y decisiones abiertas; no inventar requisitos ni cambiar convenciones.
- Para cambios funcionales, escribir pruebas primero, ejecutar RED, implementar lo mínimo, verificar GREEN y refactorizar si hace falta. Informar comandos y resultados reales.
- El núcleo no importa FastAPI ni infraestructura de persistencia. Respetar los contratos entre módulos; no modificar archivos comunes sin coordinar.
- Seguir nombres establecidos, documentación en español y código en inglés. Aplicar SRP, DIP, ISP, KISS y YAGNI sin añadir patrones innecesarios.
- No realizar commits, pushes, merges, cambios de rama o instalaciones no autorizados. No modificar main ni reescribir historial.
- No versionar secretos, chats completos sin revisión ni datos reales. No cambiar pruebas para ocultar fallos.
- Responder con cambios, decisiones, resultados y referencias a archivos; no reproducir todo el código. No declarar tareas terminadas sin comprobación.

El integrante dirige y aprueba. La IA de gobernanza asiste en planificación y revisión; el agente ejecutor trabaja bajo autorización. Las herramientas concretas se identifican en el registro real de prompts.
