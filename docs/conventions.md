# Convenciones

## Nombres

| Elemento | Formato | Ejemplo |
| --- | --- | --- |
| Módulo / archivo Python | snake_case | order_repository.py |
| Clase | PascalCase | OrderRepository |
| Función / variable | snake_case | confirm_order |
| Constante | UPPER_CASE | DEFAULT_TIMEOUT |
| Prueba | test_*.py / test_<behavior> | test_order_confirmation.py |
| Documento SDD | nombres fijos en minúscula | spec.md, plan.md, tasks.md |
| Identificadores de requisitos | RF, RNF, RN, RT | RN-03 |
| Criterios y tareas | prefijo del módulo | CA-ORD-01, T-ORD-01 |

Código, identificadores y commits en inglés; documentación, comentarios explicativos y descripción de PR en español. Usar nombres de dominio consistentes, tipos explícitos en contratos y docstrings breves cuando aporten información. No repetir el código en comentarios.

## Documentación

Redacción técnica directa: propósito, decisión, motivo, ejemplo y verificación cuando corresponda. Evitar texto ornamental, repetir tablas o explicar conceptos genéricos. El README es estable. spec describe qué; plan describe cómo; tasks registra avance. El registro de prompts conserva evidencia y decisiones, no bloques completos de implementación.

## Diseño

Separar responsabilidades, depender de puertos pequeños e inyectar adaptadores. Usar Repository y Adapter cuando resuelvan una necesidad. No crear clases, capas o patrones por formalidad. Toda modificación de nombres o contratos compartidos requiere coordinación.

Los paquetes Python contienen __init__.py vacío mientras no necesiten inicialización explícita. No utilizar .gitkeep en los paquetes. Las dependencias comunes se modifican de forma coordinada en requirements.txt.
