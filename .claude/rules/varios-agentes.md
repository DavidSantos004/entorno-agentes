---
paths:
  - "orca.yaml"
  - "scripts/preparar-worktree.sh"
  - "scripts/revisar-secretos.sh"
  - "scripts/numero-de-historia.py"
  - ".claude/hooks/**"
  - ".claude/settings.json"
  - "docs/orca/**"
---
# Reglas para trabajar con varios agentes en paralelo (Orca, worktrees)

- **Cada agente en su worktree**, con rama sacada de `desarrollo` y PR de vuelta a `desarrollo`; nunca a `integracion` ni a `produccion` (las mueve el líder del proyecto). Un worktree nuevo se prepara con `scripts/preparar-worktree.sh` (Orca lo corre por `orca.yaml`).
- **Una sola app corriendo**: solo UN agente a la vez verifica en el navegador; los demás se limitan a typecheck y pruebas. Quien vaya a verificar en el navegador lo dice antes y avisa al terminar.
- **La base local es compartida**: un agente puede crear lo que necesite con los datos de prueba, pero solo quien tiene el turno del navegador vuelve a sembrar o borra datos, y avisando.
- **Nadie espera para siempre**: pruebas y typecheck en PRIMER PLANO con tiempo máximo (`timeout 600 ...`), nunca esperando el aviso de un proceso en segundo plano. El coordinador pone tope a cada espera: si un agente pasa unos 10 minutos sin entregar o solo manda latidos, lee su salida (`orca orchestration worker-read`, `orca terminal read --screen`) y sus procesos (`pgrep -f vitest`), y lo destraba (`orca orchestration send`) o lo relanza en su worktree. Tras reiniciar Orca o el equipo, revisa `orca orchestration worker-list` y relanza lo que quedó `abandoned`.
- **Un revisor crítico por solicitud**: ningún cambio se une sin que otro agente, con la plantilla `docs/orca/revision.md`, lo haya leído y probado. El revisor no corrige: reporta; corrige el autor.
- **Los bloqueos son del harness, no de la memoria del agente** (`.claude/hooks/bloqueos.py`, PreToolUse de Bash): push a ramas protegidas o desde ellas, merge de PR, comandos contra la base de producción sin solo lectura, commits con `Co-Authored-By` de asistentes o bots o que nombren al asistente, y commits con claves, archivos `.env` o una contraseña escrita junto a un correo real (los mismos patrones que `scripts/revisar-secretos.sh`, que corre en CI sobre todo el repo). Valen para todos, en cualquier máquina; necesitan `python3` en el PATH. Un bloqueo nuevo lleva su prueba en `test_bloqueos.py`, que muestra que bloquea y que lo de todos los días pasa.
- **El número de una nota de historia lo pone el harness, no quien la escribe**: `python3 scripts/numero-de-historia.py` da el siguiente libre mirando todas las ramas (locales y de origin, tras un fetch); el hook `numero_historia.py` bloquea escribir `docs/historia/F-0xx.md` con un número que ya usa otra rama, y el PR falla si repite uno de la base. Una rama sin subir no la ve nadie: el coordinador reparte los números de sus agentes y sube las ramas pronto. Historia: `docs/historia/F-003.md`.
