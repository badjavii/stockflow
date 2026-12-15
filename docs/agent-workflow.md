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

No solicitar todos los documentos y código en un solo prompt. El análisis no cambia archivos; la ejecución requiere autorización explícita. Los integrantes revisan nombres, contratos y decisiones, no dejan que la IA los imponga. Cada etapa puede necesitar varias interacciones, pero no exige un commit por prompt.

Para cada ciclo TDD registrar comando, resultado real, criterio y referencia a commit o evidencia. El fallo por configuración no acredita RED. La regresión se ejecuta antes de integrar; no se marca tarea completada sin verificar.

## Registro

Cada responsable mantiene docs/prompts/<módulo>.md. El índice es docs/PROMPTS.md. Registrar prompt exacto, agente y modo real, síntesis fiel de respuesta, observación humana y referencia a código/pruebas. No copiar bloques completos de código ni inventar resultados. Exportaciones originales permanecen locales y excluidas de Git.

El guardado automático de chats propuesto por Gustavo se abordará como utilidad auxiliar. La captura nativa de cada agente debe comprobarse localmente; mientras tanto usar exportación manual o el importador de registros revisados. No publicar historiales ni secretos automáticamente.
