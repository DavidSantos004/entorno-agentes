# `.claude/`: lo que Claude Code carga y lo que el harness exige

Esta carpeta es el entorno del agente. Cuatro cosas, cada una con su README:

| Carpeta o archivo | Qué es | Cuándo actúa |
|---|---|---|
| [`rules/`](rules/README.md) | Reglas de un área del código, una frase cada una, con `paths:` | Solo cuando el agente lee o edita un archivo de esa área |
| [`skills/`](skills/README.md) | Procedimientos de varios pasos (`/verificar`, `/revisar`, `/cerrar-cambio`) | Cuando el agente (o tú) los invoca |
| [`hooks/`](hooks/README.md) | Programas que el harness corre antes de una acción y que pueden bloquearla | Antes de cada comando de shell y antes de crear una nota de historia |
| `settings.json` | Conecta los hooks a sus eventos | Al arrancar la sesión y en cada `PreToolUse` |

`CLAUDE.md`, en la raíz del repo, es la quinta pieza: lo que se carga en toda sesión. La regla para decidir dónde va cada cosa está en la sección **Estructura de la documentación** de ese archivo, y la idea es una sola: **lo que se carga siempre tiene que ser corto; lo que es largo se carga bajo demanda; lo que no debe pasar nunca lo exige un hook, no un texto.**

## Por qué tres mecanismos y no uno

Claude Code lee `CLAUDE.md` y las reglas como instrucciones: las sigue casi siempre, pero no son configuración que se cumpla sola (la documentación oficial lo dice así, y recomienda un hook `PreToolUse` para lo que de verdad hay que impedir). De ahí la división:

- **Instrucciones** (`CLAUDE.md`, `rules/`): cómo trabajar, qué convenciones, qué reglas del dominio. Si el agente las rompe, el revisor lo ve.
- **Procedimientos** (`skills/`): pasos que se repiten y que no conviene tener siempre en contexto. Se cargan al invocarlos.
- **Bloqueos** (`hooks/`): push a ramas protegidas, merge de PR, escritura en producción, claves en un commit, número de nota repetido. Si el agente lo intenta, el comando no corre. Con pruebas.

## `settings.json`, línea por línea

```json
{
  "hooks": {
    "SessionStart": [
      { "hooks": [ { "type": "command", "command": "bash \"$CLAUDE_PROJECT_DIR/scripts/revisar-claude-md.sh\"" } ] }
    ],
    "PreToolUse": [
      { "matcher": "Bash",       "hooks": [ { "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/bloqueos.py\"" } ] },
      { "matcher": "Write|Bash", "hooks": [ { "type": "command", "command": "python3 \"$CLAUDE_PROJECT_DIR/.claude/hooks/numero_historia.py\"" } ] }
    ]
  }
}
```

- `SessionStart`: al abrir la sesión corre `revisar-claude-md.sh`, que avisa si `CLAUDE.md` o una regla pasó del tope. Es un aviso, no un bloqueo.
- `PreToolUse` con `matcher: "Bash"`: antes de cada comando de shell corre `bloqueos.py`. Si sale con código 2, el comando no se ejecuta y el agente recibe el motivo.
- `PreToolUse` con `matcher: "Write|Bash"`: antes de escribir un archivo o correr un comando, `numero_historia.py` mira si se está creando una nota de historia con un número que ya usa otra rama.
- `$CLAUDE_PROJECT_DIR` es la raíz del repo, la ponga donde la ponga cada persona. Por eso no hay rutas personales y el mismo archivo sirve en cualquier máquina y en cualquier worktree.

`settings.local.json` (ignorado por git) es donde cada persona pone lo suyo: permisos, modelo, lo que no debe ir al repo.

## Qué pasa si falta `python3`

Claude Code trata el error de un hook como no bloqueante: si `python3` no está en el PATH, los hooks fallan en silencio y **no bloquean nada**. Compruébalo la primera vez con `python3 .claude/hooks/test_bloqueos.py` y, dentro de Claude Code, pidiendo un `git push origin produccion --dry-run`: tiene que salir bloqueado.
