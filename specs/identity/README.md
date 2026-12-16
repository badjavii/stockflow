# identity

Responsabilidad: Javier Otero (badjavii); RF-01 a RF-04.

Documentos SDD aprobados y avance de tareas:
- [spec.md](spec.md): especificación aprobada (`CA-ID-01` a `CA-ID-20`).
- [plan.md](plan.md): plan de implementación aprobado y alineado con `users` y Alembic en `develop`.
- [tasks.md](tasks.md):
  - `T-ID-01` (Dominio y contratos): completada y verificada (`34 passed` en pruebas de dominio/contratos).
  - `T-ID-02` (Infraestructura y persistencia): completada y verificada (`67 passed` en unitarias Identity; `10 passed` en PostgreSQL 17 aislado; migración `b21ee5d4c351`; `160 passed` en regresión completa con BD aislada).
  - `T-ID-03` (Registro e inicialización): completada y verificada (`100 passed` en unitarias Identity; `17 passed` en PostgreSQL 17 temporal aislado; `182 passed` en unitarias totales; `200 passed` en suite completa con BD aislada).
  - `T-ID-04` (Autenticación y autorización): completada y verificada (`46 passed` en pruebas de JWT y autenticación; `154 passed` en unitarias Identity; `236 passed` en unitarias totales; `237 passed, 17 skipped` en suite completa sin PostgreSQL).
  - `T-ID-05`: pendiente de ejecución.

Siguiente etapa: auditoría/commit de `T-ID-04` e inicio de `T-ID-05` (integración HTTP, dependencias FastAPI, registro centralizado de routers y arranque Compose) aplicando la convención de documentación Python estilo Doxygen definida en [convenciones](../../docs/conventions.md).
