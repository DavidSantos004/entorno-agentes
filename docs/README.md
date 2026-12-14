# `docs/`: lo que se lee bajo demanda

Nada de esta carpeta se carga solo en una sesión. Se lee cuando hace falta el porqué de algo, o se le pasa a un agente como spec.

| Carpeta | Qué es |
|---|---|
| [`historia/`](historia/README.md) | una nota por feature o incidente: qué pasó, medición, decisiones y por qué |
| [`orca/`](orca/README.md) | plantillas del spec que recibe un agente al arrancar en Orca: la tarea y la revisión |
| `PENDIENTES.md` | lo que quedó abierto al cerrar cada cambio (lo crea `/cerrar-cambio` la primera vez) |

## `historia/`

**Por qué existe.** El `CLAUDE.md` de un proyecto real creció hasta 388.000 caracteres porque cada feature dejaba ahí su historia completa; las reglas se perdían entre la narrativa y Claude Code avisaba del tamaño. La solución fue separar: la **regla** vigente, en una frase, va a `.claude/rules/<area>.md` y se carga sola al tocar esa área; la **historia** completa va aquí y se lee con `grep -l "palabra" docs/historia/*.md` cuando alguien necesita el contexto de una decisión.

**Una nota** tiene cuatro partes: qué pasó, medición (números, reproducción), decisión (qué se hizo y qué se descartó) y qué regla dejó, citando el archivo. Los tres ejemplos de la plantilla:

- `F-001`: un endpoint que devolvía datos sin validar el acceso al recurso. Regla en `permisos.md`.
- `F-002`: la primera ola de agentes en paralelo y lo que dejó en `varios-agentes.md`.
- `F-003`: dos ramas con el mismo número de nota, y cómo el número pasó a darlo el harness.

**El número** lo da `python3 scripts/numero-de-historia.py`; el hook no deja repetir uno de otra rama. `F-0xxb` amplía una nota existente. Cada nota tiene su fila en `historia/README.md`.

## `orca/`

Un agente en Orca arranca en un worktree limpio y solo tiene tres cosas: el spec que le pasas, `CLAUDE.md` y las reglas del área que toque. Por eso el spec se escribe **para alguien que no vio la conversación**. Hay dos plantillas:

- `tarea.md`: para el agente que programa. Tarea en una frase (el resultado para quien usa la app), contexto, qué cambiar, qué no tocar, qué puede editar, cómo se prueba (en primer plano, con tope, y la prueba nueva tiene que fallar con el código anterior), y cómo entrega (commit, push a su rama, PR a la rama de trabajo, `/cerrar-cambio`, `worker_done`).
- `revision.md`: para el revisor crítico, lanzado sobre el mismo worktree del autor cuando este termina. Lleva el reporte del autor pegado y le pide seguir `/revisar` sin corregir nada.

Cómo se usan con la CLI de Orca está en el README principal, sección **Cómo lo uso con Orca, paso a paso**.
