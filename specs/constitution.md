# Constitución de trabajo

1. Alcance. API REST con FastAPI, PostgreSQL, UUID, OAuth2/JWT y Docker Compose. No frontend ni funciones adicionales sin aprobación.
2. SDD. Necesidad, requisitos, especificación, plan, tareas, pruebas, implementación y verificación. Revisar cada documento antes del siguiente. Definir RF, RNF, RN, restricciones y criterios observables.
3. TDD. Prueba primero; RED por el comportamiento faltante, GREEN mediante implementación mínima, refactor si procede y regresión. Agrupar comportamientos relacionados sin perder evidencia.
4. Arquitectura. Monolito modular hexagonal. Dominio y aplicación independientes de tecnologías externas. Usar puertos específicos, inyección de dependencias y adaptadores. No duplicar reglas.
5. Integridad y seguridad. UUID y referencias válidas, hash de contraseñas, control de rol y propiedad, secretos fuera de Git. Confirmación y descuento de stock atómicos y seguros ante concurrencia.
6. Diseño. Preferir soluciones sencillas, cohesionadas y comprobables. Aplicar SRP, DIP, ISP, DRY, KISS y YAGNI según necesidad.
7. Gobernanza. El integrante es responsable de sus decisiones y del código. La IA propone; el equipo aprueba. Registrar prompts relevantes, resultados y observaciones reales.
8. Git. Una rama por integrante, commits por hitos y revisión cruzada. main solo para entrega estable; conservar el historial.
9. Terminado. Criterios cubiertos, pruebas ejecutadas, regresión, revisión del diff, tareas y memoria actualizadas y revisión humana. No confundir planificación con ejecución.
