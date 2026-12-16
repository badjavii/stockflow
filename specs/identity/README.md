# identity

Responsabilidad: Javier Otero (badjavii); RF-01 a RF-04.

Documentos SDD aprobados y avance de tareas:
- [spec.md](spec.md): especificación aprobada (`CA-ID-01` a `CA-ID-20`).
- [plan.md](plan.md): plan de implementación aprobado y alineado con `users` y Alembic en `develop`.
- [tasks.md](tasks.md):
  - `T-ID-01` (Dominio y contratos): completada y verificada (`34 passed` en unitarias de Identity; `117 passed` en regresión local).
  - `T-ID-02` a `T-ID-05`: pendientes de ejecución.

Siguiente etapa: auditoría/commit de `T-ID-01` e inicio de `T-ID-02` (infraestructura y persistencia) aplicando la convención de documentación Python estilo Doxygen definida en [convenciones](../../docs/conventions.md).
