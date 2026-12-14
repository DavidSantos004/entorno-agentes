# `docs/orca/`: el spec que recibe cada agente

Orca abre cada agente en su propio worktree, sacado de la rama base del repo, y le pasa un texto al arrancar. Ese texto es todo el contexto que tiene además de `CLAUDE.md` y las reglas del área; no ve la conversación en la que se decidió la tarea. Estas dos plantillas son la forma de ese texto.

| Plantilla | Para quién | Cómo se lanza |
|---|---|---|
| `tarea.md` | el agente que programa | `orca worktree create --name <tarea> --agent claude --prompt "$(cat /tmp/tarea.md)"` o, con coordinador, `orca orchestration worker-start --worktree new-child --spec-file /tmp/tarea.md` |
| `revision.md` | el agente que revisa | `orca orchestration worker-start --worktree <selector-del-worktree-del-autor> --spec-file /tmp/revision.md` |

## Qué lleva un spec de tarea y por qué

- **Tarea en una frase, para quien usa la app.** "El filtro de fechas incluye los dos días", no "cambiar DateFilter.tsx". Lo primero deja al agente decidir cómo; lo segundo lo empuja a tocar solo ese archivo aunque el problema esté en otro.
- **Contexto**: de dónde viene (solicitud, incidente, nota de historia) y qué se midió. Sin esto el agente vuelve a investigar lo que ya se sabe.
- **Qué cambiar / Qué no tocar / Puedes editar.** Los límites evitan los rediseños de lo que ya funciona y que dos agentes se pisen tocando lo mismo.
- **Cómo se prueba**, con los comandos exactos, en primer plano y con tope, y el requisito de que la prueba nueva falle con el código anterior. El revisor lo va a comprobar.
- **Entrega**: commit en su rama, push, PR a la rama de trabajo, `/cerrar-cambio`, y el reporte `worker_done` con qué cambió, evidencia (comandos y salida) y qué quedó abierto. Ese reporte es lo que lee el coordinador y lo que se pega en el spec del revisor.

## Qué lleva un spec de revisión

El reporte del autor pegado tal cual, y la instrucción de seguir `/revisar` sin corregir nada. Dice si el revisor tiene o no el turno del navegador, porque solo un agente verifica en el navegador a la vez. La forma del reporte (bloquea la unión, conviene arreglar, verificado, veredicto) está en la skill; el coordinador la usa para decidir si devuelve el trabajo al autor con `orca orchestration send` o lo deja listo para que la persona lo una.
