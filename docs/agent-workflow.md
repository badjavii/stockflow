# Desarrollo asistido por IA

El integrante dirige su módulo, revisa cada propuesta y aprueba los cambios. Puede utilizar una IA de gobernanza para planificar, preparar instrucciones y auditar, y un agente ejecutor para realizar las tareas autorizadas. Javier utiliza ChatGPT como apoyo de gobernanza y prevé trabajar con Antigravity; los demás registrarán sus herramientas reales.

## SDD y TDD

| Etapa | Resultado |
| --- | --- |
| Análisis | Necesidades, RF, RNF, reglas, restricciones y preguntas |
| Especificación | spec.md revisado y aprobado |
| Plan | plan.md revisado y aprobado |
| Tareas | tasks.md con 3–5 tareas principales como orientación |
| RED | Prueba ejecutada con fallo esperado |
| GREEN | Implementación mínima y prueba superada |
| Refactor | Mejora si procede y regresión |
| Revisión | Diff, evidencia, decisiones y PR |

No solicitar todos los documentos y código en un solo prompt. El análisis no cambia archivos salvo el registro de prompts; la ejecución requiere autorización explícita. Los integrantes revisan nombres, contratos y decisiones, no dejan que la IA los imponga. Cada etapa puede necesitar varias interacciones, pero no exige un commit por prompt.

Para cada ciclo TDD registrar comando, resultado real, criterio y referencia a commit o evidencia. El fallo por configuración no acredita RED. La regresión se ejecuta antes de integrar; no se marca tarea completada sin verificar.

## Registro

AGENTS.md establece el registro obligatorio al finalizar cada interacción relevante. El agente registra el prompt con una redacción clara, técnica y concisa que conserve fielmente el propósito, las instrucciones y las restricciones de la solicitud, y documenta en la respuesta los resultados, decisiones y verificaciones reales de forma directa, sin código fuente, explicaciones innecesarias, secretos ni datos innecesarios. Fecha, agente y etapa se presentan como líneas independientes. Cada integrante revisa los registros antes del commit; no se crea un commit por interacción.

Esta es una instrucción de trabajo, no un capturador externo ni una garantía de que todos los agentes admitan escritura en modo de planificación. En sesiones de solo lectura el agente devuelve la entrada para que el integrante la guarde. El índice es docs/PROMPTS.md. El historial original, si se exporta, permanece en .local/ y fuera de Git.
