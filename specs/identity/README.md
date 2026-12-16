# identity

Responsabilidad: Javier Otero (badjavii); RF-01 a RF-04.

Documentos SDD aprobados y avance de tareas:
- [spec.md](spec.md): especificación aprobada (`CA-ID-01` a `CA-ID-20`).
- [plan.md](plan.md): plan de implementación aprobado y alineado con `users` y Alembic en `develop`.
- [tasks.md](tasks.md):
  - `T-ID-01` (Dominio y contratos): completada y verificada (`34 passed` en pruebas de dominio/contratos).
  - `T-ID-02` (Infraestructura y persistencia): completada y verificada (`67 passed` en unitarias Identity; `10 passed` en PostgreSQL 17 aislado; migración `b21ee5d4c351`; `160 passed` en regresión completa con BD aislada).
  - `T-ID-03` a `T-ID-05`: pendientes de ejecución.

Siguiente etapa: auditoría/commit de `T-ID-02` e inicio de `T-ID-03` (registro e inicialización) aplicando la convención de documentación Python estilo Doxygen definida en [convenciones](../../docs/conventions.md).
