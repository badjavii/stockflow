# Git workflow

## Ramas

| Rama | Propósito |
| --- | --- |
| main | Versión estable para entrega |
| develop | Integración |
| javier/identity | Usuarios, autenticación y autorización |
| gustavo/inventory | Productos y stock |
| integrante/orders | Pedidos y confirmación (nombre provisional) |

Una rama permanente por integrante. javier/setup es la única excepción de arranque, para integrar la base común. No crear ramas por archivo, prompt, prueba o refactor. Conservar historial; no force push. La rama provisional de Orders se sustituirá por el nombre del responsable cuando se confirme, sin perder commits.

```mermaid
flowchart BT
    J[javier/identity] -->|PR| D[develop]
    G[gustavo/inventory] -->|PR| D
    O[integrante/orders] -->|PR| D
    D -->|PR de entrega| M[main]
```

## Commits

Formato: `<type>(<scope>): <imperative-summary>`. Tipos: docs, test, feat, fix, refactor, chore, ci. Agrupar cambios relacionados por hitos, no por archivo. Mantener evidencia de RED antes de GREEN. No fabricar contribuciones ni reescribir historial.

```text
docs(identity): define module specification
docs(identity): establish plan and tasks
test(identity): define authentication behavior
feat(identity): implement authentication and authorization
fix(identity): resolve integration findings
```

No existe una cuota de commits. Los cambios documentales y de código pueden agrupar varias tareas relacionadas, respetando aprobaciones y evidencia TDD.

## Trabajo e integración

```bash
git fetch origin
git switch develop
git pull --ff-only origin develop
git switch --track origin/javier/identity
# En sesiones posteriores: git switch javier/identity
git merge origin/develop
git status
```

Cada integrante abre PR a develop por hito integrable, documenta alcance, pruebas y pendientes y solicita revisión de un compañero. Usar merge commit para conservar autoría y secuencia. Coordinar los archivos comunes con Javier. Al finalizar, PR develop → main y verificación local de la versión de entrega.

No hacer push directo a main o develop fuera de la inicialización autorizada. La política de revisión no supone que las reglas de protección estén configuradas en GitHub.
